"""Pruebas con cadenas sintéticas. No descargan pesos ni usan la caché del piloto."""
from dataclasses import asdict, replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.eval.stability import (
    binary_comparison, boundaries, f1, observation, perturb, repeat_details, stress_details,
    stress_plan, summarize_repeats, words,
)
from src.eval.stability_runner import (
    atomic, generate_stage, resume, stages, structured_observation, summary,
)
from src.structurer import segment_into_clauses


SAMPLE = "Revisa las tarifas, entrega un resumen mañana."
SLOT = ((1, "ACTIVE", "GOAL", 1),)


class StabilityTests(unittest.TestCase):
    def test_change_only_one_mark(self):
        for a, b in ((SAMPLE, SAMPLE.replace(",", ".")), (SAMPLE.replace(",", "."), SAMPLE)):
            self.assertEqual(perturb(a), b)
            self.assertEqual(words(a), words(b))
            self.assertNotEqual(boundaries(a), boundaries(b))

    def test_protect(self):
        for s in ("Lee el 3.14 antes", "Mira el /data/nombre. Luego sigue",
                  "Mira el 42, luego continúa", "Una palabra.", "Usa el prof. para abreviar",
                  "Sigue el bloque \x60un valor, menos otro\x60 en silencio",
                  "Escribe el archivo.ext. Usa comillas", "Mira la URL. Después comenta"):
            self.assertIsNone(perturb(s), s)

    def test_order_and_duplicates(self):
        x = replace(observation("a", "a"), before=SLOT, after=SLOT)
        y = replace(x, after=((1, "ACTIVE", "GOAL", 2),), before=None)
        runs = [[x]]*9 + [[y]]
        d = repeat_details(runs, True)[0]
        self.assertEqual(d["eos"], 1)
        self.assertAlmostEqual(d["csa"], 36/45)
        self.assertEqual(d["csa_pre_pairs"], 36)
        self.assertEqual(d["csa_pre"], 1)
        self.assertEqual(f1(SLOT, SLOT*2), 2/3)
        self.assertEqual(f1(SLOT*2, SLOT), 2/3)

    def test_missing(self):
        x = observation("a", "a")
        for runs in ([], [[x]]*9, [[x]]*9 + [[x, x]], [[x]]*9 + [[replace(x, called=False)]]):
            with self.assertRaises(ValueError):
                repeat_details(runs, False)
        with self.assertRaises(ValueError):
            repeat_details([[x]] * 10, True)

    def test_baseline_and_order(self):
        texts = [SAMPLE, "Copia sin cambios", "Marca el calendario. Mantén el borrador."]
        targets, passes = stress_plan(texts)
        self.assertEqual(set(targets), {0, 2})
        for i in [0, 2]:
            self.assertEqual(passes[0][i:i+2], list(reversed(passes[1][i:i+2])))
        first = [observation(t, t) for t in texts]
        out = [[observation(t, t if not v else "otro texto") for _, v, t in seq] for seq in passes]
        rows = stress_details(texts, first, out)
        self.assertEqual(rows[0]["payload_strict_change"], 1)
        # Una salida diferente en el control invalida la atribución estricta.
        p = next(k for k, (i, v, _) in enumerate(passes[1]) if i == 0 and not v)
        out[1][p] = observation("caso", "cambio aleatorio")
        rows = stress_details(texts, first, out)
        self.assertEqual(rows[0]["payload_control_unstable"], 1)
        self.assertEqual(rows[0]["payload_strict_change"], 0)
        with self.assertRaises(ValueError):
            stress_details(texts, first, out[:1])

    def test_bypass_and_fallback_are_not_attempted_parses(self):
        x = structured_observation(SAMPLE, segment_into_clauses(SAMPLE), None, called=False)
        self.assertTrue(x.passed)
        self.assertFalse(x.fallback)
        case = "eh quiero un resumen"
        y = structured_observation(case, segment_into_clauses(case), {"units": []})
        self.assertTrue(y.fallback)
        d = repeat_details([[x,y]]*10, True)
        s = summarize_repeats(d, [0,1])
        self.assertEqual(s["csa_pairs"], 90)
        self.assertEqual(s["csa_pre_pairs"], 0)
        self.assertEqual(s["calls"], 10)
        self.assertEqual(s["fallback_runs"], 10)
        self.assertEqual(s["passthrough_runs"], 10)

    def test_header_like_content_and_repairs(self):
        t = "eh, resume 21 días"
        unit = {"source_ids":[1], "status":"ACTIVE", "slot":"GOAL", "order_key":1,
                "clean_text":"## Prueba\nresume 21 días"}
        x = structured_observation(t, segment_into_clauses(t), {"units":[unit]})
        self.assertFalse(x.repaired)
        self.assertEqual(x.payload, observation(t, unit["clean_text"]).payload)
        unit["clean_text"] = "resume"
        y = structured_observation(t, segment_into_clauses(t), {"units":[unit]})
        self.assertTrue(y.repaired)
        self.assertEqual(y.payload, observation(t, t).payload)

    def test_paired(self):
        comp = binary_comparison([1, 0], [1, 0])
        self.assertEqual(comp["wilcoxon_defined"], 0)
        self.assertNotIn("wilcoxon_p", comp)
        comp = binary_comparison([1]*6+[0], [0]*7)
        self.assertEqual(comp["wilcoxon_p"], 2/64)
        self.assertEqual(comp["wilcoxon_w"], 0)
        self.assertEqual(comp["delta"]["n"], 7)
        with self.assertRaises(ValueError):
            binary_comparison([0], [1, 0])

    def test_resume_and_non_disclosure(self):
        texts = [SAMPLE, "eh prepara el borrador, explica todos los detalles"]
        items = [{"raw_text":t, "source":"test"} for t in texts]
        plan = list(stages(texts))
        self.assertEqual(len(plan), 24)

        class Fake:
            A3_SYSTEM_PROMPT = "extraer"
            _strip_think = staticmethod(str.strip)
            _extract_json_obj = staticmethod(lambda t: None)

        def infer(prompts, structured):
            for _ in prompts:
                yield "texto privado simulado", False

        done = {k: generate_stage(data, arm, infer, Fake) for k, arm, data in plan}
        with TemporaryDirectory() as temp:
            path = Path(temp)/"stage.state"
            atomic(path, {"key":"example", "completed":{k:[asdict(o) for o in r] for k,r in done.items()}})
            self.assertNotIn("simulado", path.read_text())
            self.assertEqual(resume(path, "example", plan), done)
            with self.assertRaises(ValueError):
                resume(path, "other", plan)
            with self.assertRaises(ValueError):
                resume(path, "example", plan[:-1])
        self.assertEqual(summary(items, {"A3_r0":done["A3_r0"]})["complete"], 0)
        report = summary(items, done)
        self.assertEqual(report["complete"], 1)
        self.assertEqual(report["A3"]["stress"]["all"]["payload_strict_change"], 0)
        self.assertEqual(report["A3"]["repeats"]["all"]["attempted"], 1)
        self.assertEqual(report["A2_free"]["repeats"]["a3_called"]["calls"], 10)
        self.assertNotIn("simulado", json.dumps(report))

        def numeric(obj):
            if isinstance(obj, dict):
                for v in obj.values():
                    numeric(v)
            else:
                self.assertIn(type(obj), (int, float))
        numeric(report)
