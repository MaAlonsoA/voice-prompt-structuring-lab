from importlib.util import find_spec
from itertools import product,combinations
import unittest

from scripts.select_disjoint_histories import available, select, summarize


def record(i, authors, follow=-1):
    def row(j,user,role,parent):
        return dict(role=role,message_id=f"msg{i}.{j}",user_id=user,
                    text=f"Material de prueba para una respuesta escrita en el ejemplo {i} parte {j}",
                    lang="es",deleted=False,synthetic=False,review_result=True,replies=[],parent_id=parent)
    r = row(0,authors[0],"prompter",None)
    for k,user in enumerate(authors[1:]):
        a = row(k+1,user,"assistant",r["message_id"])
        if k==follow:
            a["replies"] = [row(100,"sub","prompter",a["message_id"])]
        r["replies"].append(a)
    return dict(prompt=r,message_tree_id=r["message_id"],tree_state="ready_for_export")


class TestPacking(unittest.TestCase):
    def test_validation(self):
        rows = available([record(1,["p","q","r"]),record(2,["q","s","t"])])
        self.assertEqual(summarize(rows,[[0,0,1]],1,False)["authors"],3)
        for sample in [[[0,0,1],[1,0,1]], [[0,-1,0]], [[0,0,0]], [[0,0,2]], [[0,True,1]]]:
            with self.assertRaises(ValueError):
                summarize(rows,sample,2,False)
        with self.assertRaises(ValueError):
            summarize(rows,[[0,0,1]],1,True)

    @unittest.skipUnless(find_spec("scipy"),"Solucionador opcional")
    def test_optimum_matches_enumeration(self):
        cases = [record(1,["a","b","c","d"],1), record(2,["c","d","f","g"],0),
                 record(3,["b","f","g","h"],2), record(4,["i","j","k"]),
                 record(5,["j","g","m","l"],1)]
        rows = available(cases)
        options = [[None]+list(combinations(range(len(opts)),2)) for _,opts in rows]
        for need in [False,True]:
            best = 0
            for selection in product(*options):
                triple = [[i,*opt] for i,opt in enumerate(selection) if opt is not None]
                try:
                    summarize(rows,triple,len(rows),need)
                except ValueError:
                    continue
                best = max(len(triple),best)
            selected,bound = select(rows,need)
            self.assertEqual(len(selected),best)
            self.assertEqual(bound,best)
            self.assertEqual(summarize(rows,selected,bound,need)["optimal"],1)
