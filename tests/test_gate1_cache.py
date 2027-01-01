"""Pruebas con datos sintéticos del control de alineación del piloto."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.verify_gate1_cache import ARMS, VARIANTS, count_dialogues, verify


class CacheTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.bench = {}
        for split, sources in (
            ("primary", ["dictation_disfluency_en"] * 40 + ["disfl_qa"] * 30 +
             ["ifeval_injected_repair"] * 20 + ["private_spoken_corpus"] * 60),
            ("clean_ctrl", ["dictation_disfluency_en_clean"] * 15 + ["ifeval_clean"] * 15),
            ("blind_ctx", ["canard"] * 40 + ["private_recovered_ctx"] * 20),
        ):
            self.bench[split] = [
                {"id": f"{split}-{i}", "source": source, "raw_text": f"synthetic-{split}-{i}", "history": [],
                 "active_units": [], "superseded_units": []}
                for i, source in enumerate(sources)
            ]
        self.write("gate1_bench_frozen_v2", self.bench)
        self.write("gate1_bench_frozen", self.bench)
        self.gens = {
            arm: {s: [x["raw_text"] for x in self.bench[s]] for s in ("primary", "clean_ctrl")}
            for arm in ARMS
        }
        ctx = self.bench["blind_ctx"]
        self.gens["A2_FREE_QWEN35_4B"].update(
            blind_ids=[x["id"] for x in ctx], blind_free=[x["raw_text"] for x in ctx])
        self.gens["A3_QWEN4_35B_A3B_4BIT"]["blind_a3_qwen4_guarded"] = [x["raw_text"] for x in ctx]
        self.write("gate1_generations", self.gens)
        self.ctx = [{"id": x["id"], "prompts": {v: x["raw_text"] for v in VARIANTS},
                     "answers": {v: "synthetic-answer" for v in VARIANTS}} for x in ctx]
        self.write("gate1_blind_ctx_v2", self.ctx)
        self.write("gate1_determinism_v2", {k: [1.] * 30 for k in ("eos_a3", "csa_a3", "eos_free")})
        self.write("private_gold_adjudication", {"private_items": {
            x["id"]: {"active_units": [], "parse_ok": True} for x in self.bench["primary"][-60:]
        }})

    def write(self, name, obj):
        (self.root / (name + ".json")).write_text(json.dumps(obj), encoding="utf-8")

    def test_only_aggregate_counts(self):
        self.gens["A3_QWEN4_35B_A3B_4BIT"]["primary"][0] = "generated-sentinel"
        self.write("gate1_generations", self.gens)
        result = verify(self.root)
        self.assertEqual(result["unchanged"]["primary"]["A3_QWEN4_35B_A3B_4BIT"], 149)
        self.assertEqual(result["reference_parse_ok"], 60)
        self.assertNotIn("synthetic-", json.dumps(result))
        self.assertNotIn('generated-sentinel', json.dumps(result))

    def test_prior_cache_same_size_wrong_order(self):
        self.bench["primary"].reverse()
        self.write("gate1_bench_frozen", self.bench)
        with self.assertRaisesRegex(ValueError, "desalineados"):
            verify(self.root)

    def test_changed_raw_control(self):
        self.gens["A0_RAW"]["clean_ctrl"][0] = "other"
        self.write("gate1_generations", self.gens)
        with self.assertRaisesRegex(ValueError, "alterado"):
            verify(self.root)

    def test_context_order(self):
        self.write("gate1_blind_ctx_v2", self.ctx[::-1])
        with self.assertRaisesRegex(ValueError, "desalineados"):
            verify(self.root)

    def test_exposure_is_not_answer_variation(self):
        for row in self.ctx[:2]:
            row["prompts"]["lightctx_a3"] = "changed"
        self.ctx[3]["answers"]["lightctx_a3"] = "other"
        self.write("gate1_blind_ctx_v2", self.ctx)
        counts = verify(self.root)["exposure"]["lightctx_a3"]["canard"]
        self.assertEqual(counts["changed"], 2)
        self.assertEqual(counts["unique_history_windows_changed"], 1)
        self.assertEqual(counts["same_prompt_different_answer"], 1)

    def test_group_matching_and_ambiguity(self):
        examples = [{"id": f"q_validation_C_{group}_q#{i}", "text": question, "history": "First? Next."}
                    for i, (group, question) in enumerate([(1, "X"), (1, "Y"), (1, "Z"), (2, "Z")])]
        bank = [{"source": "canard", "raw_text": q, "history": [{"text": "First?"}, {"text": "Next."}]}
                for q in ("X", "Y", "Z", "absent")]
        self.assertEqual(count_dialogues(bank, examples), {"matched": 2, "distinct_dialogues": 1, "unresolved": 2})
