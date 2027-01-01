"""Tests unitarios de segmentacion, invariantes, guardrails A3 y compilador F1..F4."""
from __future__ import annotations

import unittest

from src.structurer import (
    SemanticIR,
    SemanticUnit,
    build_muesli_v15_prompt,
    compile_ir,
    extract_invariants,
    flat_ir_json_schema,
    run_a1_lexical_only,
    segment_into_clauses,
    should_passthrough,
    verify_and_repair_ir,
)


class StructurerTests(unittest.TestCase):
    def test_segmenter_protects_paths_flags_and_splits_repairs(self) -> None:
        raw = (
            "Revisa src/app/main.py con --max-retries 3, o sea no espera, "
            "mejor usa 5 intentos y no modifiques config/prod.yaml."
        )
        clauses = segment_into_clauses(raw)
        self.assertGreaterEqual(len(clauses), 2)
        joined = " ".join(c.text for c in clauses)
        self.assertIn("src/app/main.py", joined)
        self.assertIn("--max-retries", joined)
        self.assertIn("config/prod.yaml", joined)

    def test_invariants_extraction(self) -> None:
        raw = "No subas ese archivo config_v2.yaml ni ejecutes --force, usa solo lectura sobre lo anterior."
        inv = extract_invariants(raw)
        self.assertIn("config_v2.yaml", inv.literals)
        self.assertIn("--force", inv.literals)
        self.assertIn("no_subas", inv.prohibition_cues)
        self.assertIn("solo_lectura", inv.prohibition_cues)
        self.assertTrue(len(inv.deictic_anchors) >= 1)

    def test_guardrail_recovers_missing_clause_literal_and_prohibition(self) -> None:
        raw = (
            "Primero analiza api/users_service.py buscando latencia alta en consultas de base de datos, "
            "luego propón dos alternativas claras, y finalmente no modifiques ningún archivo en producción "
            "ni ejecutes --deploy sin confirmación explícita."
        )
        clauses = segment_into_clauses(raw)
        # Simular extractor defectuoso que omite la ultima clausula y borra el path de la primera
        bad_ir = SemanticIR(
            speech_act="TASK_EXECUTION",
            units=[
                SemanticUnit(
                    source_ids=[1],
                    status="ACTIVE",
                    slot="GOAL",
                    order_key=1,
                    clean_text="Analiza el servicio buscando latencia alta.",
                )
            ],
        )
        repaired, report = verify_and_repair_ir(raw, clauses, bad_ir, allow_passthrough=False)
        self.assertTrue(len(report.recovered_missing_clauses) >= 1)
        self.assertTrue(len(report.repaired_literal_units) >= 1)
        compiled = compile_ir(repaired, "F2_TYPED_MARKDOWN", report=report, raw_text=raw)
        self.assertIn("api/users_service.py", compiled)
        self.assertIn("--deploy", compiled)
        self.assertIn("no modifiques", compiled.lower())

    def test_guardrail_preserves_deictics_in_blind_mode(self) -> None:
        raw = (
            "Haz exactamente lo mismo que hicimos antes sobre ese archivo de configuración, "
            "pero manteniendo compatibilidad con Python 3.11 y avisándome antes de guardar cambios."
        )
        clauses = segment_into_clauses(raw)
        bad_ir = SemanticIR(
            speech_act="FOLLOWUP_EDIT",
            units=[
                SemanticUnit(
                    source_ids=[c.id for c in clauses],
                    status="ACTIVE",
                    slot="GOAL",
                    order_key=1,
                    clean_text="Aplica cambios compatibles con Python 3.11 y avísame antes de guardar.",
                )
            ],
        )
        repaired, report = verify_and_repair_ir(raw, clauses, bad_ir, preserve_deictics=True, allow_passthrough=False)
        self.assertTrue(len(report.repaired_deictic_units) >= 1)
        compiled = compile_ir(repaired, "F1_CLEAN_PROSE", report=report, raw_text=raw)
        self.assertIn("ese archivo", compiled.lower())

    def test_short_clean_passthrough(self) -> None:
        raw = "Explícame brevemente qué hace esta función."
        clauses = segment_into_clauses(raw)
        repaired, report = verify_and_repair_ir(raw, clauses, None)
        self.assertTrue(report.passthrough)
        self.assertEqual(compile_ir(repaired, "F2_TYPED_MARKDOWN", report=report, raw_text=raw), raw)

    def test_compiler_all_four_formats_share_same_content(self) -> None:
        ir = SemanticIR(
            speech_act="ANALYTICAL_IDEATION",
            units=[
                SemanticUnit(source_ids=[1], status="ACTIVE", slot="GOAL", order_key=1, clean_text="Evaluar caché local"),
                SemanticUnit(source_ids=[2], status="ACTIVE", slot="IDEA", order_key=2, clean_text="Usar SQLite en disco"),
                SemanticUnit(source_ids=[3], status="ACTIVE", slot="HYPOTHESIS", order_key=3, clean_text="Reduce latencia p95"),
                SemanticUnit(source_ids=[4], status="ACTIVE", slot="ARGUMENT_EVIDENCE", rel_target=3, order_key=4, clean_text="Evita viajes de red"),
                SemanticUnit(source_ids=[5], status="ACTIVE", slot="PROHIBITION_PERMISSION", order_key=5, clean_text="No usar memoria ilimitada"),
                SemanticUnit(source_ids=[6], status="SUPERSEDED", slot="IDEA", order_key=6, clean_text="Usar Redis remoto"),
            ],
        )
        for fmt, marker in [
            ("F1_CLEAN_PROSE", "Evaluar caché local."),
            ("F2_TYPED_MARKDOWN", "## Hipótesis 1"),
            ("F3_XML_SEMANTIC", '<hypothesis id="1">'),
            ("F4_COMPACT_SPEC", "[HIP-1]"),
        ]:
            out = compile_ir(ir, fmt)
            self.assertIn(marker, out)
            self.assertNotIn("Redis remoto", out)

    def test_a1_lexical_and_muesli_prompt(self) -> None:
        self.assertEqual(run_a1_lexical_only("eh, el el archivo, um, está listo"), "el archivo, está listo")
        p = build_muesli_v15_prompt("hola mundo")
        self.assertTrue(p.startswith("<|im_start|>user\n"))
        self.assertIn("<think>\n\n</think>", p)

    def test_semantic_ir_coercion_aliases_and_flat_schema(self) -> None:
        # Coercion de "S1", "[S2]", escalar 3, alias en espanol, clean_clause, lista desnuda y flat schema
        raw_payload = [
            {
                "source_ids": ["S1", "[s2]"],
                "status": "RECTIFICADO",
                "superseded_by": "S3",
                "slot": "OBJETIVO",
                "rel_target": "",
                "clean_clause": "Haz el resumen en dos frases",
            },
            {
                "source_ids": "3",
                "status": "vigente",
                "superseded_by": "null",
                "slot": "HIPÓTESIS",
                "rel_target": "S1",
                "text": "Es mas claro usar cinco puntos con --verbose.",
            },
        ]
        ir = SemanticIR.model_validate(raw_payload)
        self.assertEqual(ir.speech_act, "TASK_EXECUTION")
        self.assertEqual(ir.units[0].source_ids, [1, 2])
        self.assertEqual(ir.units[0].status, "SUPERSEDED")
        self.assertEqual(ir.units[0].superseded_by, 3)
        self.assertEqual(ir.units[0].slot, "GOAL")
        self.assertIsNone(ir.units[0].rel_target)
        self.assertEqual(ir.units[0].order_key, 1)
        self.assertEqual(ir.units[1].source_ids, [3])
        self.assertEqual(ir.units[1].status, "ACTIVE")
        self.assertIsNone(ir.units[1].superseded_by)
        self.assertEqual(ir.units[1].slot, "HYPOTHESIS")
        self.assertEqual(ir.units[1].rel_target, 1)
        self.assertEqual(ir.units[1].order_key, 2)

        # speech_act_global alias
        ir2 = SemanticIR.model_validate({"speech_act_global": "FOLLOW_UP_EDIT", "units": raw_payload[1:]})
        self.assertEqual(ir2.speech_act, "FOLLOWUP_EDIT")

        # Esquema plano sin $defs ni $ref
        schema = flat_ir_json_schema()
        self.assertNotIn("$defs", schema)
        self.assertNotIn("$ref", str(schema))
        self.assertEqual(schema["additionalProperties"], False)
        self.assertEqual(schema["properties"]["units"]["items"]["additionalProperties"], False)

        # Passthrough helper exportado
        short_raw = "Explícame brevemente qué hace esta función."
        self.assertTrue(should_passthrough(short_raw, segment_into_clauses(short_raw), None))


if __name__ == "__main__":
    unittest.main()
