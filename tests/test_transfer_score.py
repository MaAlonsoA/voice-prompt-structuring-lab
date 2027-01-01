"""Prueba de contabilidad con una réplica artificial, sin banco de transferencia."""
import copy
from dataclasses import replace
import unittest

from scripts.verify_transfer import verify
from src.eval.relations import Reading
from src.eval.spanish_calibration import load_bank
from src.eval.transfer_score import score


class TransferScoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bank = load_bank()
        cls.groups = bank + tuple(tuple(replace(v, case=replace(v.case, scene_id=v.case.scene_id + 30))
                                         for v in group) for group in bank)
        cls.ok = {(rep,i,k):Reading(v.state.values()) for rep in range(2)
                  for i,g in enumerate(cls.groups) for k,v in enumerate(g)}

    def test_exact_limits_and_abstention(self):
        for count,expected in [(36,1), (37,0)]:
            readings = dict(self.ok)
            for i in range(count):
                readings[1,i,i%6] = Reading(None)
            data = score(self.groups, readings)
            verify(data)
            self.assertEqual(data["passed"], expected)
            self.assertEqual(data["calibration"]["total"]["invalid"], count)
        with self.assertRaises(ValueError):
            score(self.groups, {})
        for k, threshold in [(5,30), (2,60)]:
            for n in (threshold, threshold+1):
                readings = dict(self.ok)
                for i in range(n):
                    for rep in (0,1):
                        readings[rep,i,k] = Reading(self.groups[i][0].case.key.values())
                out = score(self.groups, readings)
                verify(out)
                self.assertEqual(out["passed"], int(n == threshold))

    def test_reject_inconsistency(self):
        d = score(self.groups, self.ok)
        verify(d)
        for key in ["by_scene","by_form","by_kind","by_style"]:
            bad = copy.deepcopy(d)
            first = next(iter(bad["calibration"][key].values()))
            first["state_exact"] -= 1
            with self.assertRaises(ValueError):
                verify(bad)
        d["passed"] = False
        with self.assertRaises(ValueError):
            verify(d)
