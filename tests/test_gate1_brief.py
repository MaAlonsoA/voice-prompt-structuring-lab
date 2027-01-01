import json
import re
import unittest

from scripts.build_gate1_brief import PAGE, START, END, payload, render


class BriefTests(unittest.TestCase):
    def test_brief_is_up_to_date(self):
        page = PAGE.read_text(encoding="utf-8")
        generated = payload()
        self.assertEqual(page, render(page, generated))
        data = json.loads(page.split(START)[1].split(END)[0])
        self.assertEqual(data, generated)
        self.assertEqual(data["ni"]["10_90"][4], 5364)
        self.assertEqual(data["ni"]["5_90"][4], 21128)
        self.assertEqual(data["series"][0]["lines"][0]["groups"]["a3_called"]["n"], 98)
        self.assertEqual(data["readers"]["reader"]["all"]["omission"]["exact"], 99)
        self.assertEqual(data["readers"]["control"]["all"]["reactivation"]["false_accept"], 12)
        self.assertEqual(data["order"]["AP_BP"]["all"]["changed"], 502)
        self.assertEqual(data["order"]["AP_AQ"]["all"]["changed"], 11)
        self.assertEqual((data["disjoint"], data["with_followup"]), (597, 267))
        self.assertEqual(data["silent"]["PP"], 58)
        self.assertEqual(sum(data["silent"].values()), 300)
        self.assertEqual((data["context"], data["modified"], data["long"]), (60, 18, 21))

    def test_no_external_dependencies(self):
        page = PAGE.read_text(encoding="utf-8")
        for token in ("<script src", "<iframe", "import(", "fetch(", "@import", "XMLHttpRequest", "localStorage"):
            self.assertNotIn(token, page)
        ids = re.findall(r' id="([^"]+)"', page)
        self.assertEqual(len(ids),len(set(ids)))
        self.assertTrue(set(re.findall(r'data-panel="([^"]+)"', page)).issubset(ids))
        self.assertTrue(set(re.findall(r'el\("([^"]+)"\)', page)).issubset(ids))
