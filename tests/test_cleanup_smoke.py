"""Verificación con salidas artificiales. No se cargan modelos en las pruebas unitarias."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import unittest

from scripts.verify_gate1_reports import load_report, verify_smoke
from src.eval.cleanup_smoke import VERSIONS, cases, schedule, digits, measure, aggregate, turn_end


class CleanupSmokeTests(unittest.TestCase):
    def test_end_of_turn_is_distinct_from_end_of_document(self):
        for doc, start, end in [(248044,248045,248046),(65503,65504,65505)]:
            ids = {"<|im_start|>":[start],"<|im_end|>":[end],"<|endoftext|>":[doc]}
            self.assertEqual(turn_end(ids.get, doc), end)
            with self.assertRaises(ValueError):
                turn_end(ids.get, end)
            ids["<|im_end|>"] = [end,doc]
            with self.assertRaises(ValueError):
                turn_end(ids.get, doc)

    def test_numeric_boundaries(self):
        self.assertEqual(digits("7, 17 y 32."), (7,17,32))
        self.assertEqual(digits("17.5, 1,2 y X32."), ())
        a = cases()[0]
        self.assertEqual(measure(a, a.text, False)["ordered"], 1)
        self.assertEqual(measure(a, "1"+str(a.current), False)["current"], 0)

    def test_orientations(self):
        rows = cases()
        self.assertEqual(len(rows), 12*2*2*4)
        counts = Counter()
        sequences = {i:[] for i in range(len(rows))}
        for repeat,version,ids in schedule(rows):
            self.assertEqual(len(ids),len(rows)//2)
            for i in ids:
                counts[repeat,version,i] += 1
                sequences[i].append(version)
        self.assertEqual(len(counts), 4*len(rows))
        self.assertEqual(set(counts.values()),{1})
        orders = Counter(tuple(s) for s in sequences.values())
        self.assertEqual(orders, {("v15","v16","v16","v15"):96,("v16","v15","v15","v16"):96})
        for row in rows:
            self.assertEqual(len(set([row.current,row.previous,row.other])),3)
            if row.form in ("clean","mention"):
                self.assertEqual(digits(row.text),row.target)
            else:
                self.assertEqual(digits(row.text),(row.previous,row.current,row.other))

    def test_counterfactual(self):
        rows = cases()
        outputs = {(ver,j,i):(" ".join(map(str,row.target)),False)
                   for i,row in enumerate(rows) for ver in VERSIONS for j in (0,1)}
        tokens = {(v,i):10 for v in VERSIONS for i in range(len(rows))}
        outputs["v16",1,0] = ("",True)
        a = aggregate(rows,outputs,tokens)
        part = a["versions"]["v16"]["es"]["clean"]
        self.assertEqual(part["ordered_both"],23)
        self.assertEqual(part["families_both_directions"],11)
        self.assertEqual(part["output_unstable"],1)
        self.assertEqual(part["limit_any"],1)
        self.assertEqual(part["empty_any"],1)
        self.assertEqual(a["paired"]["by_version"]["es"]["clean"]["a_only"],1)
        self.assertEqual(a["paired"]["v16"]["by_language"]["clean"]["a_only"],1)
        self.assertEqual(a["paired"]["v16"]["by_form"]["es"]["clean_within"]["b_only"],1)
        verify_smoke(a)
        for key, value in [("other", 0), ("ordered", True), ("unexpected", 0), ("n", 23),
                           ("input_tokens", "240"), ("families_both_directions", 12)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                bad = deepcopy(a)
                bad["versions"]["v16"]["es"]["clean"][key] = value
                verify_smoke(bad)
        table = a["paired"]["by_version"]["es"]["clean"]
        table["a_only"], table["b_only"] = 0, 1
        with self.assertRaises(ValueError):
            verify_smoke(a)

    def test_published_smoke_report(self):
        path = Path(__file__).resolve().parents[1] / "registry/gate1_cleanup_smoke.json"
        verify_smoke(load_report(path))
