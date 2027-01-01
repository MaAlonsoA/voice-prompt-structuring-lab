from copy import deepcopy
from dataclasses import asdict, replace
import unittest

from scripts.verify_stability_report import (
    ELIGIBLE, ORIGINALS, STRESS, verify, verify_pair,
)
from src.eval.stability import binary_comparison, observation, repeat_details, summarize_repeats
from scripts.verify_stability_state import agreement, verify as verify_state


def fixture(crossover, archive=None):
    """Reproducir la estructura del informe con observaciones constantes ficticias."""
    data = dict(n=150, r=10, complete=1, planned=24, stages=24, max_tokens=900, seed=42)
    if crossover:
        data.update(one_first=5, four_first=5)
    groups = {k:list(range(n)) for k,n in ORIGINALS.items()}
    groups["private"] = list(range(90,150))
    groups["a3_bypass"] = list(range(98,150))
    for arm in (("one","four") if crossover else ("A3","A2_free")):
        structured = arm != "A2_free"
        obs = observation("prueba", "prueba")
        if structured:
            slot = ((1, "ACTIVE", "GOAL", 1),)
            obs = replace(obs, before=slot, after=slot)
            bypass = replace(obs, before=None, called=False, passed=True)
            row = [obs]*98 + [bypass]*52
        else:
            row = [obs]*150
        if archive is not None:
            for i in range(10):
                archive[arm+"_r"+str(i)] = [asdict(x) for x in row]
            for i in range(2):
                archive[arm+"_s"+str(i)] = [None]*192
        details = repeat_details([row]*10, structured)
        repeats = {k:summarize_repeats(details, ids, with_intervals=k=="all") for k,ids in groups.items()}
        stress = {}
        for key, n in ELIGIBLE.items():
            unchanged = dict(all=14, public=13, private=1, long_80=2, prior_30=13,
                             a3_called=14, same_boundaries=14).get(key,0)
            skips = dict(all=17, public=17, a3_bypass=17, different_boundaries=17).get(key,0)
            d = dict.fromkeys(STRESS,0)
            d.update(n=n, segmentation_changed=n-unchanged, attempted=n-skips if structured else n)
            if structured and unchanged:
                d.update(comparable_slots=unchanged, slots_changed_both=0)
            stress[key] = d
        data[arm] = dict(runs=10,n_still_identical=150,repeats=repeats,stress=stress)
    data["paired_eos"] = {k:binary_comparison([1]*n,[1]*n)
                          for k,n in (("all",150),("a3_called",98))}
    return data


class ReportTests(unittest.TestCase):
    def test_independent_recount(self):
        data = {}
        report = fixture(False, data)
        verify_state({"completed":data}, report)
        data["A3_r9"][42]["payload"] = "simulated"
        with self.assertRaises(ValueError):
            verify_state({"completed":data}, report)
        self.assertAlmostEqual(agreement([{"x":[[1],[1]]}, {"x":[[1]]}], "x")[0], 2/3)

    def test_paired_statistics(self):
        pair = binary_comparison([1]*6+[0,0], [0]*6+[1,0])
        verify_pair(pair,8,6,1)
        for key in ("wilcoxon_p", "wilcoxon_w", "a_only", "b_only", "both", "neither"):
            altered = dict(pair)
            altered[key] += .01
            with self.assertRaises(ValueError):
                verify_pair(altered,8,6,1)

    def test_two_designs(self):
        for crossover in (True,False):
            d = fixture(crossover)
            verify(d, crossover=crossover)
            with self.assertRaises(ValueError):
                verify(d, crossover=not crossover)

    def test_reject_incomplete_nonnumeric_or_inconsistent(self):
        good = fixture(False)
        paths = [
            ("complete", 0), ("n", 151), ("stages", 23), ("r", 9),
            ("A3.repeats.all.csa_n", 149), ("A3.repeats.all.csa_pre", "1.0"),
            ("A3.repeats.public.csa_pairs", 2), ("A3.repeats.all.eos_interval.mean", float("nan")),
            ("A3.repeats.all.notes", "dato"), ("A3.repeats.private.eos", 0),
            ("A3.stress.private.routing_changed", 1), ("A3.stress.all.payload_strict_change", 88),
            ("A2_free.stress.public.comparable_slots", 0), ("paired_eos.all.neither", 3),
            ("paired_eos.a3_called.delta.mean", True),
        ]
        for path, value in paths:
            with self.subTest(path=path):
                bad = deepcopy(good)
                item, parts = bad, path.split(".")
                for key in parts[:-1]:
                    item = item[key]
                item[parts[-1]] = value
                with self.assertRaises(ValueError):
                    verify(bad)
