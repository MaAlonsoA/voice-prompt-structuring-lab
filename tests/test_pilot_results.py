"""Verifica que los agregados se construyen sin copiar campos libres del nodo."""
import unittest

from scripts.pilot_results import project
from scripts.verify_gate1_cache import ARMS, VARIANTS


class PilotResultsTests(unittest.TestCase):
    def setUp(self):
        def interval():
            return {"mean": 0.5, "ci_low": 0.25, "ci_high": 0.75}

        arms = {}
        for arm in ARMS:
            metrics = {m: interval() for m in ("AIR", "CCOR", "RIL", "HIR", "CODR")}
            arms[arm] = {
                **metrics, "n_counts": {m.lower(): 2 for m in metrics},
                "AIR_PUBLIC_GOLD": 0, "AIR_PRIVATE_GOLD": 1, "LIEC": 1, "PER": 0,
                "meta": {"other": "omit", "parsed_ok": 1, "fallbacks": 0, "passthroughs": 0,
                         "repaired_literal_items": 0, "repaired_prohibition_items": 0, "repaired_deictic_items": 0},
            }
        ctx = {v: {"RRA": interval(), "DCR": 0, "p_value_holm": 1} for v in VARIANTS}
        ctx.update(n_total=60, n_private_recovered=20, n_canard=40)
        pairs = {v: {"all": {"both": 29, "raw_only": 1, "variant_only": 1, "neither": 29},
                     "modified": {"both": 0, "raw_only": 1, "variant_only": 1, "neither": 0}}
                 for v in VARIANTS[1:]}
        self.scores = {"scope": "exploratory_pilot_only", "bench_version": "v2", "arms": arms,
                       "context_paired_counts": pairs, "blind_ctx": ctx,
                       "determinism": {"R": 10, "n_items": 30, "A3_EOS": 1, "A3_CSA": 1, "A2_FREE_EOS_R3": 1}}
        self.audit = {
            "unchanged": {s: {k: 1 for k in ARMS} for s in ("primary", "clean_ctrl")},
            "context_unchanged": {v: (60 if v == "direct_raw" else 58) for v in VARIANTS},
            "public_groups": {"matched": 40, "distinct_dialogues": 40, "unresolved": 0},
            "private_overlap": 0, "private_unique_histories": 20, "private_with_retractions": 1,
            "reference_parse_ok": 60,
        }
        self.denominators = {
            group: dict(items=1, distinct_inputs=1, long_inputs=1, deictic_inputs=0, unchanged_reference_prompts=0,
                        permission_inputs=0, literal_inputs=0, critical_inputs=1, retraction_inputs=1,
                        retraction_units=1, active_units=1, critical_units=1)
            for group in ("primary_public", "primary_private", "context_public", "context_private")
        }

    def build(self):
        return project(self.scores, self.audit, self.denominators)

    def test_numeric_only_and_consistent(self):
        def check(value):
            if isinstance(value, dict):
                for key, v in value.items():
                    self.assertNotEqual(key, "other")
                    check(v)
            else:
                self.assertIn(type(value), (int, float))

        data = self.build()
        check(data)
        self.assertEqual(data["context"]["direct_raw"]["agreement"]["events"], 30)

    def test_reject_text_even_at_a_known_key(self):
        self.audit["private_overlap"] = "omit"
        with self.assertRaises(ValueError):
            self.build()

    def test_reject_pair_disagreement(self):
        self.scores["context_paired_counts"]["blind_free"]["modified"]["neither"] += 1
        with self.assertRaises(ValueError):
            self.build()

    def test_reject_changed_holm_and_nonfinite(self):
        self.scores["blind_ctx"]["blind_free"]["p_value_holm"] = 0.25
        with self.assertRaisesRegex(ValueError, "Holm"):
            self.build()
        self.scores["arms"]["A0_RAW"]["AIR"]["mean"] = float("nan")
        with self.assertRaisesRegex(ValueError, "Tasa"):
            self.build()
