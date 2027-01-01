import unittest

from scripts.pilot_invariants import check_condition, inspect_bank


class InvariantAuditTests(unittest.TestCase):
    def test_overlapping_literals_count_as_active(self):
        item = {
            "raw_text": "No subas 22 ni 33 ni 44.",
            "active_units": [{"text": "No subas 22."}],
            "superseded_units": ["22 y 33"],
        }
        counts = check_condition([item], ["Un mensaje."], {"PER": 1, "LIEC": 0})
        self.assertEqual(counts, {"missing_items": 1, "missing_literals": 3, "active": 1,
                                  "only_in_superseded": 1, "neither": 1, "per_notes": 1})
        with self.assertRaises(ValueError):
            check_condition([item], ["Un mensaje."], {"PER": 1, "LIEC": 1})

    def test_clean_reference_must_be_present(self):
        clean = [{"raw_text": "Una prueba", "active_units": [{"text": "Otra prueba"}]}]
        with self.assertRaisesRegex(ValueError, "ausentes"):
            inspect_bank({"clean_ctrl": clean}, {"A0_RAW": {"clean_ctrl": ["Una prueba"]}}, {})
