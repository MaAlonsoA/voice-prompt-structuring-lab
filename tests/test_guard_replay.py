import unittest

from src.eval.guard_replay import (
    anchor_counts, bounded, literal_counts, mechanism, origin, permissions, presented_twice,
)


class GuardReplay(unittest.TestCase):
    def test_strict_boundaries(self):
        for lit, txt in (("7","17"), ("7","7,03"), ("7","4.7"), ("--blue","--blue-old"),
                         ("7","x7"), ("7","7a"), ("A42","a42"), ("nota.csv","prenota.csv")):
            self.assertFalse(bounded(lit,txt))
        for lit, txt in (("7","7, luego"), ("3,5","Pesa 3,5 g"), ("--blue","usa --blue."),
                         ("nota.csv","La nota.csv."), ("22%","22% de algo")):
            self.assertTrue(bounded(lit,txt))
        self.assertEqual(mechanism("7","17"),"substring")
        self.assertEqual(mechanism("Alfa","alfa"),"case_only")
        self.assertEqual(mechanism("1,2","1.2"),"decimal")
        self.assertEqual(mechanism("café","cafe"),"other_normalization")

    def test_status(self):
        row={"raw_text":"Usa 7.", "active_units":[{"text":"Usa 7."}], "superseded_units":["7 y 8"]}
        self.assertEqual(origin("7",row),"active")
        self.assertEqual(origin("8",row),"superseded_only")
        self.assertEqual(origin("9",row),"unresolved")
        counts, ratios=presented_twice([row],["Usa 17."],literal_counts)
        self.assertEqual(ratios,[1.0])
        self.assertEqual(counts["active"],1)
        self.assertEqual(counts["flagged_items"],1)
        self.assertEqual(counts["all_literals"],counts["eligible"]+counts["excluded"])

    def test_no_permission_inference(self):
        rows=[{"raw_text":t} for t in ("Pregúntame antes de ir.", "No envíes el pedido.", "Do not touch.")]
        self.assertEqual(permissions(rows),dict(items=3,baseline=1,added_normalized=1,added_labels=1,
                                                generic_negation=1,generic_without_baseline=1))

    def test_anchor(self):
        rows=[{"raw_text":"Revisa eso."},{"raw_text":"Mira el otro."},{"raw_text":"Lee."}]
        c=presented_twice(rows,["Revisa el proceso.","Mira el primero.","Lee."],anchor_counts)
        self.assertEqual(c["partial_items"],1)
        self.assertEqual(c["dcr_alarms"],1)
        self.assertEqual(c["no_anchor"],1)
        with self.assertRaises(ValueError):
            presented_twice(rows,[],anchor_counts)


class ReplayAggregates(unittest.TestCase):
    def test_counts_only_and_original_scores(self):
        import json
        from pathlib import Path
        from scripts.verify_gate1_cache import ARMS, VARIANTS
        from src.eval.guard_replay import REASONS, STATUS
        base = Path(__file__).resolve().parents[1] / "registry"
        replay = json.loads((base / "gate1_guard_replay.json").read_text())
        frozen = json.loads((base / "gate1_pilot_v2.json").read_text())
        self.assertEqual(set(replay), {"permissions", "primary", "context"})
        self.assertEqual(set(replay["permissions"]), {"public", "private"})
        self.assertEqual(set(replay["primary"]), set(ARMS))
        self.assertEqual(set(replay["context"]), set(VARIANTS))
        for group in replay.values():
            for record in group.values():
                for value in record.values():
                    self.assertIs(type(value), int)
                    self.assertTrue(0 <= value <= record["items"] <= 150)
        for group in replay["permissions"].values():
            self.assertEqual(set(group), set(permissions([])))
        for arm, c in replay["primary"].items():
            self.assertEqual(set(c), set(literal_counts([],[])[0]))
            self.assertEqual(c["eligible"]+c["excluded"], c["all_literals"])
            self.assertLessEqual(c["flagged"], c["accepted"])
            self.assertLessEqual(c["accepted"], c["eligible"])
            self.assertEqual(c["flagged"], sum(c[k] for k in REASONS))
            self.assertEqual(c["flagged"], sum(c[k] for k in STATUS))
            self.assertEqual(round(c["original_per"]/c["items"],4), frozen["arms"][arm]["PER"])
        for variant, c in replay["context"].items():
            self.assertEqual(set(c), set(anchor_counts([],[])))
            self.assertEqual(c["missing"]+c["accepted"], c["anchors"])
            self.assertLessEqual(c["partial_anchors"], c["accepted"])
            self.assertEqual(round(c["dcr_alarms"]/c["items"],4), frozen["context"][variant]["DCR"])
        self.assertEqual(replay["context"]["blind_free"]["partial_anchors"], 1)
        self.assertEqual(replay["context"]["direct_raw"]["partial_anchors"], 0)
