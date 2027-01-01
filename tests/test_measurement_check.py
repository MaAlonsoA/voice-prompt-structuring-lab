import copy
import unittest

from scripts.check_object_measurements import check_report
from src.eval.object_reader import diagnose
from src.eval.relations import Reading, summarize
from src.eval.spanish_calibration import load_bank


class IndependentAccountingTest(unittest.TestCase):
    def test_all_mutations_with_abstention_and_disagreement(self):
        groups = load_bank()
        answers = {(rep,i,k):v.state.values() for rep in (0,1)
                   for i,g in enumerate(groups) for k,v in enumerate(g)}
        for j in range(6):
            answers[1,10,j] = None
            answers[1,20,j] = (None,"U",None,"X")
            answers[0,30,j] = answers[1,30,j] = groups[30][0].case.key.values()
            answers[0,40,j] = answers[1,40,j] = (None,"U",None,"P")
        reads = {key:Reading(value) for key,value in answers.items()}
        base,_ = summarize(groups,reads,"reader")
        report = diagnose(groups,reads,base)
        check_report(groups,answers,report)
        wrong = copy.deepcopy(answers)
        wrong[0,30,4] = groups[30][4].state.values()
        with self.assertRaises(ValueError):
            check_report(groups,wrong,report)
        wrong.pop((1,20,0))
        with self.assertRaises(ValueError):
            check_report(groups,wrong,report)
