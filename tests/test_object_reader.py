import copy
import unittest

from scripts.verify_object_reader import verify
from src.eval.object_reader import Query, messages, parse_one, questions, read_batch, run
from src.eval.relations import Reading
from src.eval.spanish_calibration import load_bank


class ObjectReadingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = load_bank()
        cls.lookup = {v.text: v.state.values() for g in cls.groups for v in g}

    def test_strict_parser(self):
        for raw in ('[true,"P"]','[-1,"V"]','[1.1,"P"]','[3,"?"]','[3,"V",1]',
                    '[[1,"P"],[2,"V"]]', '{}', 'texto', '[5,"P"] y algo más'):
            self.assertIsNone(parse_one(raw))
        self.assertEqual(parse_one('[null,"U"]'), (None, "U"))
        self.assertEqual(parse_one('[0,"X"]'), (0, "X"))

    def test_independent_queries_and_alignment(self):
        v = self.groups[0][0]
        scene = v.case.scene
        requests = [(scene, "entrada", flag) for flag in (False, True)]
        def fake(queries):
            self.assertEqual([q.name for q in queries], [scene.first, scene.second]
                             + [scene.second, scene.first])
            return [Reading((7, "V") if q.name == scene.first else (5, "P")) for q in queries]
        self.assertEqual(read_batch(requests, fake), [Reading((7,"V",5,"P"))]*2)
        with self.assertRaises(ValueError):
            read_batch(requests, lambda q: [Reading(None)])
        self.assertEqual(read_batch(requests[:1], lambda q: [Reading(None), Reading((2,"P"),True)]),
                         [Reading(None, True)])
        one = questions(scene,"consulta",False)[0]
        self.assertEqual(one, Query("consulta",scene.first,scene.item,scene.action))
        self.assertNotIn(scene.second, messages(one)[1]["content"])

    def test_all_controls_and_omission_blind_spot(self):
        def read(requests, silent=False):
            out = []
            for _, text, _ in requests:
                x = self.lookup[text]
                if silent:
                    x = tuple("P" if t == "U" else t for t in x)
                out.append(Reading(x))
            return out
        result, review = run(self.groups, read, progress=False)
        verify(result)
        self.assertEqual(result["passed"], 1)
        self.assertEqual(result["omission_table"]["UU"], 300)
        self.assertEqual(len(review.split("-")[-1]), 30)
        wrong, _ = run(self.groups, lambda jobs: read(jobs, True), progress=False)
        verify(wrong)
        self.assertEqual(wrong["calibration"]["r1_enabled"], 1)
        self.assertEqual(wrong["passed"], 0)
        self.assertEqual(wrong["omission_table"]["PP"], 300)
        for key,x in [("passed",1),("state_criteria",result["state_criteria"])]:
            bad = copy.deepcopy(wrong)
            bad[key] = x
            with self.assertRaises(ValueError):
                verify(bad)
        result["omission_table"]["UU"] -= 1
        with self.assertRaises(ValueError):
            verify(result)


if __name__ == "__main__":
    unittest.main()
