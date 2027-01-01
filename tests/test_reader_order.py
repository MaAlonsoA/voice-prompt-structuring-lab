import unittest
from copy import deepcopy

from scripts.verify_reader_order import verify
from src.eval.reader_order import CELLS, comparison, first_mention, frozen, plan, report, run
from src.eval.relations import Reading, restore
from src.eval.spanish_bank import assignment
from src.eval.spanish_calibration import load_bank


class CrossoverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = load_bank()

    def test_locked_source_and_inputs(self):
        self.assertEqual(frozen()["r1_enabled"], 0)
        p = dict(plan(self.groups))
        jobs = list(assignment(self.groups))
        self.assertEqual(tuple(p), CELLS)
        self.assertEqual(p["AP"], [(i,k,r) for rep,i,k,r in jobs if rep==0])
        self.assertEqual(p["BQ"], [(i,k,r) for rep,i,k,r in jobs if rep==1])
        self.assertEqual(p["AP"], [(i,k,not r) for i,k,r in p["BP"]])
        self.assertEqual(p["BQ"], [(i,k,not r) for i,k,r in p["AQ"]])
        self.assertEqual(set(p["AP"]), set(p["AQ"]))
        self.assertEqual(set(p["BQ"]), set(p["BP"]))

    def test_detect_only_query_sensitivity(self):
        # Lector ficticio que ignora la consigna y responde siempre por orden de mención.
        index = {v.text:v for group in self.groups for v in group}
        def fixed_order(batch):
            return [Reading(restore(index[text].state.values(), bool(first_mention(index[text])) != rev))
                    for _,text,rev in batch]
        data = run(self.groups, fixed_order, progress=False)
        s = report(self.groups, data, frozen())
        self.assertFalse(s["full_replay"])
        self.assertFalse(s["review_checked"])
        self.assertEqual(s["pairs"]["AP_AQ"]["all"]["same"], 1800)
        self.assertEqual(s["pairs"]["AP_BP"]["all"]["full_swap"], 1800)
        self.assertEqual(s["pairs"]["first_P"]["all"]["only_left"], 1800)
        self.assertEqual(s["pairs"]["first_Q"]["all"]["only_left"], 1800)
        self.assertEqual(s["omission_table"]["PU"]+s["omission_table"]["UP"], 300)
        verify(s, frozen())
        for path, value in [("pairs.AP_BP.all.changed", 42), ("omissions.BQ.X", 299),
                            ("omission_table.PP", 1), ("replay_totals.state_exact", 2),
                            ("full_replay", True), ("extra", 0)]:
            with self.subTest(path=path):
                pointer = bad = deepcopy(s)
                parts = path.split(".")
                for part in parts[:-1]:
                    pointer = pointer[part]
                pointer[parts[-1]] = value
                with self.assertRaises(ValueError):
                    verify(bad, frozen())
        del data["AP",0,0]
        with self.assertRaises(ValueError):
            report(self.groups, data, frozen())

    def test_split_changes_and_invalid(self):
        key = (12,"P",18,"V")
        x = Reading(key)
        for value, signal, swap in [((18,"P",12,"V"),"amounts_only","amounts_swapped"),
                                    ((12,"V",18,"P"),"rules_only","rules_swapped"),
                                    ((18,"V",12,"P"),"both_changed","full_swap")]:
            c = comparison(x, Reading(value), key)
            self.assertEqual(c[signal],1)
            self.assertEqual(c[swap],1)
            self.assertEqual(c["only_left"],1)
        for y in (Reading(None), Reading(key, True)):
            self.assertEqual(comparison(x,y,key)["invalid"],1)
            self.assertEqual(comparison(x,y,key)["changed"],0)
