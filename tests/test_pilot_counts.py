"""Control de los conteos de concordancia con ejemplos sintéticos."""
from __future__ import annotations

import unittest
from src.eval.pilot_context_counts import VARIANTS, count_paired


class PairedCountsTests(unittest.TestCase):
    def setUp(self):
        self.items = [{"prompts": {v: ("raw" if i % 2 == 0 or v == "direct_raw" else "new")
                                   for v in VARIANTS}} for i in range(4)]
        self.labels = {v: [1, 0, 1, 0] for v in VARIANTS}
        self.labels["direct_raw"] = [1, 1, 0, 0]
        self.cache = {v: {"RRA": {"mean": 0.5}, "p_value_holm": 1.0} for v in VARIANTS}
        self.cache["n_total"] = 4

    def test_cells(self):
        result = count_paired(self.items, self.labels, self.cache)
        self.assertEqual(set(result), set(VARIANTS[1:]))
        self.assertEqual(result["blind_free"]["all"], dict(both=1, neither=1, raw_only=1, variant_only=1))
        self.assertEqual(result["blind_free"]["modified"], dict(both=0, neither=1, raw_only=1, variant_only=0))

    def test_reject_inconsistent_aggregates(self):
        self.cache["blind_free"]["p_value_holm"] = 0.25
        with self.assertRaisesRegex(ValueError, "Holm"):
            count_paired(self.items, self.labels, self.cache)
        self.labels["direct_raw"] = [0] * 4
        with self.assertRaisesRegex(ValueError, "agregados"):
            count_paired(self.items, self.labels, self.cache)
