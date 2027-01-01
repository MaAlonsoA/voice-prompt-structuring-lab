"""Conserva el resultado del piloto y evita desbordamientos al aumentar los pares."""
import math
import unittest

from src.eval.metrics import exact_mcnemar_pvalue


class McNemarTests(unittest.TestCase):
    def test_all_possible_pilot_tables(self):
        for n in range(61):
            for b in range(n + 1):
                c = n - b
                previous = min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) * (0.5 ** n))
                self.assertEqual(exact_mcnemar_pvalue(b, c), previous)

    def test_large_balanced_and_nearly_balanced_tables(self):
        self.assertEqual(exact_mcnemar_pvalue(600, 600), 1.0)
        # Excluir únicamente la masa central de una binomial simétrica.
        expected = 1 - math.comb(6000, 3000) / (1 << 6000)
        self.assertAlmostEqual(exact_mcnemar_pvalue(2999, 3001), expected, places=14)
        self.assertEqual(exact_mcnemar_pvalue(710, 726), exact_mcnemar_pvalue(726, 710))
        self.assertGreater(exact_mcnemar_pvalue(710, 726), 0.0)

    def test_bad_counts(self):
        for value in (True, -1, 0.5):
            with self.assertRaises(ValueError):
                exact_mcnemar_pvalue(0, value)
