"""Pruebas del diseño con objetos sustitutivos. No abren el segundo banco."""
from collections import Counter
import re
import unittest

from scripts.verify_gate1_reports import load_report
from src.eval.local_reader import ROOT
from src.eval.spanish_bank import KINDS, Scene, State, Situation, mutate
from src.eval.transfer_bank import SCENES, assignment, grid, render
from src.eval.transfer_runner import CODE, DEVELOPMENT_COMMIT, require_success, unchanged


class DesignTest(unittest.TestCase):
    def test_locked_reader_and_regression_gate(self):
        for f in CODE:
            unchanged(f,DEVELOPMENT_COMMIT)
        prior = load_report(ROOT/"registry/gate1_es_reader.json")
        with self.assertRaises(ValueError):
            require_success(prior)

    def test_randomization_balances_both_dimensions(self):
        for seed in range(2):
            mix = grid(seed)
            for s in range(60):
                self.assertEqual(sum(mix[s*10+f] for f in range(10)),5)
            for f in range(10):
                self.assertEqual(sum(mix[s*10+f] for s in range(60)),30)
        plan = list(assignment([None]*600))
        self.assertEqual(len(plan),7200)
        first = plan[:3600]
        self.assertEqual(Counter(k for _,_,k,rev in first if rev),{k:300 for k in range(6)})
        for offset in range(0,3600,6):
            for a,b in zip(first[offset:offset+6],plan[offset+3600:offset+3606][::-1]):
                self.assertEqual((1,a[1],a[2],not a[3]),b)

    def test_versions_on_extra_objects(self):
        self.assertEqual(len({o for s in SCENES for o in s.objects}),120)
        scene = Scene("Queda la prueba de las vitrinas.","frascos","Arce","Brezo","remitir")
        for form in range(10):
            for i in (0,1):
                for j in (0,1):
                    key = State((124,50),("P","V") if j else ("V","P"))
                    case = Situation(0,form,scene,key,i,42,65)
                    for kind in KINDS:
                        state, old = mutate(case,kind)
                        for compact in (True,False):
                            text = render(case,state,old,compact)
                            nums = list(map(int,re.findall(r"\b\d+\b",text)))
                            self.assertCountEqual(nums,list(state.counts)+([] if compact else [old]))
                            self.assertEqual(text.count("remitir"), 1 if kind=="omission" else 2)
                            self.assertEqual(len(text.split())>=80,form>=5 and not compact)


if __name__ == "__main__":
    unittest.main()
