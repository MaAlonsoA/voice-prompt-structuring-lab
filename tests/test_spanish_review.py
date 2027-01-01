import json
import unittest

from scripts.aseptic_audit import check_path, scan_text
from src.eval.spanish_bank import bank
from src.eval.spanish_review import (
    END, FORM, START, agreement, form_content, materials, parse_code, reference, score,
)


class HumanReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = bank()

    def test_blind_html_payload(self):
        doc = FORM.read_text(encoding="utf-8")
        self.assertEqual(form_content(doc, self.groups), doc)
        obj = json.loads(doc.split(START)[1].split(END)[0])
        self.assertEqual(set(obj), {"series", "pairs"})
        self.assertEqual(len(obj["pairs"]), 30)
        self.assertTrue(all(len(p)==2 and all(type(t) is str for t in p) for p in obj["pairs"]))
        self.assertNotIn(reference(self.groups), doc)
        for forbidden in ("https://", "fetch(", "XMLHttpRequest", "localStorage", "Qwen", "MiniCheck"):
            self.assertNotIn(forbidden, doc)

    def test_exact_threshold_and_undefined(self):
        a = "ED"*15
        b = "DED" + a[3:]
        self.assertEqual(agreement(a, b)["kappa"], 0.8)
        self.assertTrue(agreement(a, b)["accepted"])
        self.assertFalse(agreement(a, "DEDE"+a[4:])["accepted"])
        self.assertIsNone(agreement("E"*30, "E"*30)["kappa"])
        self.assertEqual(agreement(a, "?"*30)["unresolved"], 30)
        self.assertFalse(agreement(a, "?" + a[1:])["accepted"])

    def test_series_and_length(self):
        tag = materials(self.groups)["series"] + "-"
        gold = reference(self.groups)
        self.assertTrue(check_path("notes.review"))
        self.assertTrue(scan_text("notes.md", tag+gold, set()))
        for bad in (gold, tag + gold[:-1], tag + "X"*30, tag + gold + "?"):
            with self.assertRaises(ValueError):
                parse_code(bad, self.groups)
        ans = score(self.groups, tag+gold, {"reader":tag+gold, "minicheck":tag+"?"*30})
        self.assertEqual(ans["human_key"]["kappa"], 1.)
        self.assertEqual(ans["human_reader"]["kappa"], 1.)
        self.assertIsNone(ans["human_minicheck"]["kappa"])
