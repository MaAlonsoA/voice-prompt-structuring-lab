"""Cálculo prospectivo y comprobaciones de referencia para ADR-003."""
from __future__ import annotations

import unittest

from scripts.plan_sample_size import paired_ni_n, zero_event_n, zero_event_upper


class PlanningTests(unittest.TestCase):
    def test_external_reference_examples(self):
        # Manual PASS 160, ejemplos 2 y 3. P01=P10 supone q=2*P01.
        self.assertEqual(paired_ni_n(0.10, margin=0.05, power=0.80), 350)
        self.assertEqual(paired_ni_n(0.10, margin=0.05, alpha=0.05), 374)
        self.assertEqual(paired_ni_n(0.20, margin=0.05, alpha=0.05), 699)

    def test_one_sided_exact_zero_events(self):
        for rate, expected in ((0.01, 299), (0.005, 598), (0.02, 149)):
            n = zero_event_n(rate)
            self.assertEqual(n, expected)
            self.assertLessEqual(zero_event_upper(n), rate)
            self.assertGreater(zero_event_upper(n-1), rate)
        self.assertAlmostEqual((1-zero_event_upper(60))**60, 0.05)

    def test_sensitivity(self):
        self.assertLess(paired_ni_n(0.05), paired_ni_n(0.10))
        self.assertLess(paired_ni_n(0.05), paired_ni_n(0.05, comparisons=4))
        self.assertLess(paired_ni_n(0.05), paired_ni_n(0.05, margin=0.005))

    def test_no_degenerate_design(self):
        for args in ((0,), (0.1, 0), (0.1, 0.01, 1), (0.1, 0.01, 0.9, 0.025, 0)):
            with self.assertRaises(ValueError):
                paired_ni_n(*args)
        with self.assertRaises(ValueError):
            zero_event_upper(0)
