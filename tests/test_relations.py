import json
import unittest
from copy import deepcopy

from scripts.verify_spanish_calibration import verify
from src.eval.relations import (
    MIN_EXACT, Reading, claims, decision, grade, messages, read_state, restore, summarize,
)
from src.eval.spanish_calibration import check_block, load_bank, reader_block, run
from src.eval.spanish_review import parse_code, reference


class ReadingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = load_bank()

    def test_strict_state(self):
        self.assertEqual(read_state('[[98,"P"],[null,"U"]]', True), (None,"U",98,"P"))
        self.assertEqual(read_state('[[0,"V"],[14,"X"]]', False), (0,"V",14,"X"))
        for bad in ["text", 9, {}, [[2,"P"]], [[1,"V"],[2,"S"]], [[True,"P"],[2,"U"]],
                    [[3,"V"], [-1,"X"]], [[1.0,"P"],[2,"V"]], [[1,"P"],[1,"U"],[3,"X"]]]:
            self.assertIsNone(read_state(json.dumps(bad), False))

    def test_order_and_hidden_answers(self):
        c = self.groups[0][0].case
        texts = messages(c.scene, "Prueba", False)
        self.assertEqual([x["role"] for x in texts], ["system", "user"])
        self.assertNotIn(str(c.retired), str(texts))
        self.assertNotIn(str(c.key.counts[c.corrected]), str(texts))
        for name in ("copy", "paraphrase", "numeric", "reactivation", "Qwen", "MiniCheck"):
            self.assertNotIn(name, str(texts))
        normal = claims(c.scene, c.key, False)
        self.assertEqual(restore(normal, True), claims(c.scene, c.key, True))
        self.assertTrue(all(c.scene.first in x for x in normal[:2]))
        self.assertTrue(all(c.scene.second in x for x in normal[2:]))

    def test_failed_or_disagreeing_readings_cannot_be_right(self):
        v = self.groups[0][2]
        a = Reading(v.state.values())
        b = list(v.state.values())
        b[2*(1-v.case.corrected)] = 999
        self.assertEqual(grade(v, a, a, "reader")["exact"], 1)
        for alternative in (Reading(None), Reading(a.value, True), Reading(tuple(b))):
            d = grade(v, a, alternative, "reader")
            self.assertEqual(d["unresolved"], 1)
            self.assertEqual(d["exact"] + d["alarm"] + d["accepted"], 0)
        d = grade(v, Reading(tuple(b)), Reading(tuple(b)), "reader")
        self.assertEqual((d["exact"], d["state_exact"]), (1, 0))

    def test_full_alignment_with_known_fixture(self):
        states = {v.text: v.state.values() for g in self.groups for v in g}
        masks = {v.text: v.mask for g in self.groups for v in g}
        def fake_reader(block):
            return [Reading(states[text]) for scene,text,rev in block]
        def fake_checker(block):
            return [Reading(masks[text]) for scene,text,key,rev in block]
        for name, fn in (("reader", fake_reader), ("minicheck", fake_checker)):
            report, code = run(self.groups, name, fn, progress=False)
            self.assertEqual(parse_code(code, self.groups), reference(self.groups))
            self.assertEqual(report["total"]["exact"], 1800)
            self.assertEqual(report["total"]["alarm"], 1200)
            self.assertEqual(report["total"]["accepted"], 600)
            self.assertEqual(report["splits"]["retired_elsewhere"]["copy"]["n"], 100)
            self.assertEqual(report["by_form"]["2"]["n"], 180)
            self.assertEqual(report["by_scene"]["7"]["n"], 60)
            self.assertEqual(report.get("r1_enabled"), 1 if name=="reader" else None)
            verify(report, name == "reader")
            for path, value in [("total.extra",0), ("by_scene.5.n", 70), ("total.n", "1800"),
                                ("splits.long_source.omission.exact", 1), ("r1_enabled",0)]:
                loc = changed = deepcopy(report)
                parts = path.split(".")
                for part in parts[:-1]:
                    loc = loc[part]
                loc[parts[-1]] = value
                with self.assertRaises(ValueError):
                    verify(changed, name == "reader")
        with self.assertRaises(ValueError):
            run(self.groups, "reader", lambda batch: [], progress=False)
        with self.assertRaises(ValueError):
            summarize(self.groups, {}, "reader")

    def test_constant_alarm_fails(self):
        for mask in ((1,1,1,1), (0,0,0,0)):
            report, _ = run(self.groups, "minicheck", lambda block: [Reading(mask)]*len(block), progress=False)
            verify(report, False)
            self.assertFalse(all(decision(report["by_kind"]).values()))

    def test_joint_rule(self):
        data = {k:dict(n=300, exact=v, unresolved=3) for k,v in MIN_EXACT.items()}
        self.assertTrue(all(decision(data).values()))
        for k in data:
            data[k]["exact"] -= 1
            self.assertFalse(all(decision(data).values()))
            data[k]["exact"] += 1
        data["copy"]["unresolved"] = 4
        self.assertFalse(all(decision(data).values()))
        data["copy"]["n"] -= 1
        with self.assertRaises(ValueError):
            decision(data)

    def test_model_adapters(self):
        class Fake:
            def encode(self, text, **kwargs):
                return [0]
            def _apply_chat(self, tok, msg):
                return "prompt"
            def _generate_batch(self, tok, model, prompts, **kwargs):
                if list(prompts) != ["prompt[["]:
                    raise ValueError()
                return [('17,"P"],[42,"V"]]', 1, 12)]
            def _score_minicheck_batch(self, tok, model, pairs, **kwargs):
                return [.5, .501, .9, .8]
        v = self.groups[0][0]
        a = reader_block(Fake(), Fake(), None, [(v.case.scene, v.text, True)])
        self.assertEqual(a[0].value, (42,"V",17,"P"))
        b = check_block(Fake(), None, None, [(v.case.scene, v.text, v.case.key, True)])
        self.assertEqual(b[0].value, (0,0,1,0))
