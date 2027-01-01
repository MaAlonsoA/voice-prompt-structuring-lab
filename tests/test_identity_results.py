"""Verifica los denominadores y la procedencia de los agregados de ADR-005."""
import json
from pathlib import Path
import unittest

from scripts.verify_gate1_cache import ARMS, VARIANTS

REGISTRY = Path(__file__).resolve().parents[1] / "registry"
CELLS = ("both", "left_only", "right_only", "neither", "unstable")
FIELDS = {*CELLS, "n", "items", "left_literal", "right_literal", "left_literal_alarm",
          "right_literal_alarm", "left_alarm_items", "right_alarm_items", "identical_docs",
          "changed_wording"}
PARTITIONS = {
    "form": {"question_mark", "instruction_opener", "other"},
    "length": {"whole", "clipped"},
    "source": {"public", "private"},
}


class IdentityResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((REGISTRY / "gate1_identity_audit.json").read_text())
        cls.pilot = json.loads((REGISTRY / "gate1_pilot_v2.json").read_text())

    def check_cells(self, counts):
        self.assertEqual(set(counts), FIELDS)
        for v in counts.values():
            self.assertIs(type(v), int)
            self.assertGreaterEqual(v, 0)
            self.assertLessEqual(v, counts["n"])
        self.assertEqual(sum(counts[k] for k in CELLS), counts["n"])
        self.assertEqual(counts["identical_docs"] + counts["changed_wording"], counts["n"])
        for side, opposite in (("left", "right"), ("right", "left")):
            alarms = counts["neither"] + counts[opposite+"_only"]
            self.assertLessEqual(counts[side+"_literal_alarm"], min(counts[side+"_literal"], alarms))
            self.assertLessEqual(counts[side+"_alarm_items"], min(counts["items"], alarms))
            self.assertLessEqual(counts[side+"_literal"], counts["n"] - counts["unstable"])

    def test_numeric_only_and_complete(self):
        def scan(obj):
            if isinstance(obj, dict):
                for v in obj.values():
                    scan(v)
            else:
                self.assertIs(type(obj), int)
                self.assertLessEqual(abs(obj), 391)
        scan(self.data)
        self.assertEqual(set(self.data), {"identity", "arms", "complete", "context_replay"})
        self.assertEqual(self.data["complete"], 1)
        self.assertEqual(set(self.data["identity"]), {"clean", "raw", "reference"})

    def test_controls(self):
        for key, n, docs in (("clean", 59, 30), ("raw", 391, 150), ("reference", 60, 60)):
            a = self.data["identity"][key]
            expected = {"all", *PARTITIONS, "inputs_over_550", "inputs_over_3000",
                        "verbatim_full_fragments", "verbatim_replay_alarms", "replay_alarms"}
            if key != "reference":
                expected.update(["original_alarms", "replay_difference"])
                self.assertEqual(a["replay_difference"], a["replay_alarms"] - a["original_alarms"])
                metric = "CODR" if key == "clean" else "HIR"
                self.assertEqual(a["original_alarms"], self.pilot["arms"]["A0_RAW"][metric]["events"])
                self.assertEqual(a["verbatim_full_fragments"], n)
            self.assertEqual(set(a), expected)
            self.check_cells(a["all"])
            self.assertEqual((a["all"]["n"], a["all"]["items"]), (n, docs))
            self.assertEqual(a["all"]["right_literal"] + a["all"]["unstable"], n)
            for name, levels in PARTITIONS.items():
                if key == "clean" and name == "source":
                    levels = {"dictation_disfluency_en_clean", "ifeval_clean"}
                self.assertEqual(set(a[name]), levels)
                for table in a[name].values():
                    self.check_cells(table)
                for field in FIELDS - {"items", "left_alarm_items", "right_alarm_items"}:
                    self.assertEqual(sum(t[field] for t in a[name].values()), a["all"][field])

    def test_original_and_replay(self):
        self.assertEqual(set(self.data["context_replay"]), set(VARIANTS))
        for variant, rec in self.data["context_replay"].items():
            self.assertEqual(set(rec), {"events", "original"})
            self.assertEqual(rec["original"], self.pilot["context"][variant]["agreement"]["events"])
            self.assertEqual(rec["events"], rec["original"])
        self.assertEqual(set(self.data["arms"]), set(ARMS))
        for name, rec in self.data["arms"].items():
            self.assertEqual(set(rec), {"CODR", "AIR"})
            for metric, n in (("CODR", 59), ("AIR", 368)):
                row = rec[metric]
                expected = {"original_events", "replay_events", "replay_difference"}
                if name != "A0_RAW":
                    expected.update(["all", "edited"])
                    self.check_cells(row["all"])
                    self.check_cells(row["edited"])
                    self.assertEqual(row["all"]["n"], n)
                    self.assertEqual(row["edited"]["n"], row["all"]["changed_wording"])
                    self.assertEqual(row["edited"]["identical_docs"], 0)
                self.assertEqual(set(row), expected)
                self.assertEqual(row["original_events"], self.pilot["arms"][name][metric]["events"])
                self.assertEqual(row["replay_events"]-row["original_events"], row["replay_difference"])
                self.assertEqual(row["replay_difference"], 0)

    def test_documented_batch_difference(self):
        a = self.data["arms"]["A2_FREE_QWEN35_4B"]["AIR"]
        self.assertEqual(a["replay_events"], 182)
        self.assertEqual(a["all"]["both"] + a["all"]["right_only"], 186)
        self.assertEqual(a["all"]["unstable"], 0)
