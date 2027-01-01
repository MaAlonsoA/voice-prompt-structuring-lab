import unittest

from scripts.pilot_denominators import describe, summarize


class TestPilotDenominators(unittest.TestCase):
    def test_counts_cases_separately_from_units_and_patterns(self):
        cases = [
            {"raw_text": "No subas el archivo ni lo edites. Solo lectura. Versión 12.",
             "active_units": [{"critical": True}, {"critical": True}],
             "superseded_units": ["X", "Y"]},
            {"raw_text": "Sin tocar el archivo", "active_units": [{"critical": False}]},
        ]
        counts = describe(cases)
        self.assertEqual(counts["permission_inputs"], 1)
        self.assertEqual(counts["critical_inputs"], 1)
        self.assertEqual(counts["critical_units"], 2)
        self.assertEqual(counts["literal_inputs"], 1)
        self.assertEqual(counts["retraction_units"], 2)
        self.assertEqual(counts["retraction_inputs"], 1)

    def test_context_uses_exact_equality_and_unique_inputs(self):
        records = [{"raw_text": "Haz lo mismo", "gold_rewrite": text, "source": "canard"}
                   for text in ("Haz lo mismo", "Haz lo mismo.")]
        counts = summarize({"primary": [], "blind_ctx": records})
        self.assertEqual(counts["context_public"], {
            "items": 2, "distinct_inputs": 1, "long_inputs": 0, "deictic_inputs": 2,
            "unchanged_reference_prompts": 1,
        })
        self.assertEqual(counts["context_private"]["items"], 0)
