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


class VoiceCounts(unittest.TestCase):
    def test_speakers_and_repeated_text(self):
        from scripts.count_dictation_controls import voice
        rows = [{"id":i, "speaker_id":i//2, "domain":d, "spoken_text":"uno",
                 "intended_text":"uno" if i==0 else "1"} for i,d in enumerate(["ai_prompt","code","other"])]
        report = voice(rows)
        self.assertEqual(report["all"]["speakers"], 2)
        self.assertEqual(report["ai_or_code"]["speakers"], 1)
        self.assertEqual(report["ai_or_code"]["distinct_spoken"], 1)
        self.assertEqual(report["ai_or_code"]["changed"], 1)

    def test_formatting_vs_preservation(self):
        from scripts.count_dictation_controls import kanso
        result = kanso([{"input":"a", "reference":"a", "track":"preservation"},
                        {"input":"b", "reference":"B.", "track":"formatting"}])
        self.assertEqual(result["preservation"]["same"], 1)
        self.assertEqual(result["formatting"]["same"], 0)

    def test_styles_of_same_task(self):
        from scripts.count_dictation_controls import dowis
        rows = [{"language":"es","task":"a","prompt_type":i,"text_prompt":"primera orden"} for i in [1,2]]
        rows.append({"language":"en","task":"a","prompt_type":2})
        report = dowis(rows)
        self.assertEqual(report["languages"], 2)
        self.assertEqual(report["spanish"], 2)
        self.assertEqual(report["spanish_distinct"], 1)
        self.assertEqual(report["spanish_tasks"], 1)

    def test_published_inventory(self):
        from pathlib import Path
        path = Path(__file__).resolve().parents[1] / "registry" / "public_bank_counts.json"
        report = json.loads(path.read_text())
        self.assertEqual(set(report), {"multiif","overlap","recap","audiomc","dowis","kanso","voice_arena"})
        def counts(obj):
            if isinstance(obj, dict):
                for v in obj.values():
                    counts(v)
            else:
                self.assertIs(type(obj), int)
                self.assertLessEqual(0, obj)
                self.assertLessEqual(obj, 4501)
        counts(report)
        es = report["multiif"]
        shared = report["overlap"]
        self.assertEqual(es["spanish_rows"], shared["shared_rows"]+shared["unseen_rows"])
        self.assertEqual(es["spanish_ifeval_keys"], shared["shared_keys"]+shared["unseen_keys"])
        self.assertEqual(es["spanish_rows"], es["spanish_with_english_version"])
        self.assertEqual(report["dowis"]["spanish"], report["dowis"]["spanish_tasks"]*10)
        mc = report["audiomc"]
        self.assertEqual(sum(v for key,v in mc.items() if key.isupper()), mc["ids"])
        self.assertEqual(report["kanso"]["preservation"]["same"], 300)
        self.assertEqual(report["voice_arena"]["ai_or_code"]["long_80"], 0)
