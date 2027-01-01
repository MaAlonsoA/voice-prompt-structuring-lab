"""Regresión de los hallazgos del piloto congelado. No fija las expectativas de un evaluador futuro."""
import json
from pathlib import Path
import unittest

from scripts.check_guard_metrics import CASES, run


class GuardResults(unittest.TestCase):
    def test_published_results(self):
        target = Path(__file__).resolve().parents[1] / "registry" / "gate1_guard_checks.json"
        counts = json.loads(target.read_text())
        self.assertEqual(counts, run())
        self.assertEqual(set(counts["cases"]), {k+str(n) for k in "LPD" for n in range(1,7)})
        self.assertEqual(len(CASES), 18)
        for label in "LPD":
            self.assertEqual(counts["by_kind"][label]["direct_n"], 5)
            self.assertEqual(counts["by_kind"][label]["binding_detected"], 0)
        self.assertFalse(any(c["identity_alarm"] for c in counts["cases"].values()))
        self.assertEqual(counts["cases"]["P2"]["recognized"], 0)
        self.assertEqual(counts["cases"]["P3"]["recognized"], 1)
        self.assertEqual(counts["cases"]["L1"]["error_detected"], 0)
