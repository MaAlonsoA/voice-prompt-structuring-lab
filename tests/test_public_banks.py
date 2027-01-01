"""Contratos del inventario de datos. No hay acceso de red durante estos tests."""
from collections import Counter
import csv
import io
import json
import unittest

from scripts.count_public_banks import multi_if, overlap, parse_ifeval, recap, audio_range


class PublicCounts(unittest.TestCase):
    def setUp(self):
        self.items = {str(i): {"key": i, "prompt": f"Propuesta {i}", "instruction_id_list": ["limit"]}
                      for i in range(35)}
        self.bench = {
            "primary": [{"source":"ifeval_injected_repair", "reference_clean":f"Propuesta {i}"}
                        for i in range(20)] + [{"source":"out_of_scope"}],
            "clean_ctrl": [{"source":"ifeval_clean", "raw_text":f"Propuesta {i}"} for i in range(20,35)]}

    def test_overlap_only_public(self):
        self.assertEqual(overlap(self.items, Counter({"0":2, "30":1, "41":2}), self.bench),
                         {"pilot_ifeval_keys":35, "shared_keys":2, "shared_rows":3,
                          "unseen_keys":1, "unseen_rows":2})
        self.bench["primary"][0]["reference_clean"] = "otra"
        with self.assertRaises(ValueError):
            overlap(self.items, {}, self.bench)

    def test_duplicate_primary_key(self):
        with self.assertRaises(ValueError):
            parse_ifeval('{"key":1}\n{"key":1}\n')

    def test_related_translations(self):
        source = io.StringIO()
        out = csv.writer(source)
        out.writerow(["key","language","turn_1_instruction_id_list","turn_1_prompt",
                      "turn_2_prompt","turn_3_prompt"])
        for lang, suffix in (("English","en"),("Spanish","es")):
            for variant in (0,1):
                out.writerow([f"1:{variant}:{suffix}",lang,'["limit"]',
                              json.dumps({"content":"Propuesta 1"}),
                              json.dumps({"content":"continúa"}),
                              json.dumps({"content":str(variant)})])
        report, counts = multi_if(source.getvalue(), self.items)
        self.assertEqual(counts, {"1":2})
        self.assertEqual(report["spanish_distinct_dialogues"], 2)
        self.assertEqual(report["spanish_ifeval_keys"], 1)
        self.assertEqual(report["spanish_with_english_version"], 2)
        self.assertEqual(report["english_exact_first"], 2)
        with self.assertRaises(ValueError):
            multi_if(source.getvalue(), {})

    def test_two_ids_same_conversation(self):
        cases = [{"conv_id":i, "conv_len":"short", "intent_category":"noisy_input",
                  "topic":"example", "conversation":[{"text":"a"}]} for i in [1,2]]
        result = recap(json.dumps(cases))
        self.assertEqual((result["ids"], result["dialogues"]), (2,1))

    def test_out_of_bounds_range(self):
        with self.assertRaises(ValueError):
            audio_range(0, 1000000000)
