"""Revisiones independientes de los textos controlados, sin cargar un modelo."""
from collections import Counter
import json
from pathlib import Path
import re
import unittest

from src.eval.spanish_bank import KINDS, assignment, bank, manifest, review_selection


ROOT = Path(__file__).resolve().parents[1]


class SpanishBankTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = bank()

    def test_design_and_reproducibility(self):
        m = manifest(self.groups)
        self.assertEqual(m, json.loads((ROOT / "registry/gate1_es_design.json").read_text()))
        self.assertEqual(m["situations"], 300)
        self.assertEqual((m["versions"], m["unique_texts"]), (1800, 1800))
        self.assertEqual((m["scenes"], m["forms"]), (30, 10))
        self.assertEqual(m["retired_active_elsewhere"], 100)
        self.assertEqual(m["upwards"], 150)
        self.assertEqual(m["compact_by_error"], {k: 150 for k in KINDS[2:]})
        self.assertEqual(Counter((s.case.corrected, s.case.key.rules.index("P"))
                                 for s, *_ in self.groups), {(i,j):75 for i in (0,1) for j in (0,1)})
        for i, g in enumerate(self.groups):
            self.assertEqual(g[0].case.idx, i)
            self.assertEqual(tuple(v.kind for v in g), KINDS)
            self.assertEqual(len(g[0].text.split()) >= 80, g[0].case.form >= 5)
        for subset in ([g for g in self.groups if g[0].case.scene_id == s] for s in range(30)):
            for k in range(2, 6):
                self.assertEqual(sum(g[k].compact for g in subset), 5)
        for f in range(10):
            for k in range(2, 6):
                self.assertEqual(sum(g[k].compact for g in self.groups if g[0].case.form == f), 15)

    def test_exact_mutations(self):
        for group in self.groups:
            c = group[0].case
            x, y = c.corrected, 1-c.corrected
            denied = c.key.rules.index("V")
            for v, changed in zip(group, [(), (), (2*y,), (1,3), (2*x,), (2*denied+1,)], strict=True):
                self.assertEqual(tuple(i for i, flag in enumerate(v.mask) if flag), changed)
            self.assertEqual(group[2].state.counts[y], c.distractor)
            self.assertEqual(group[3].state.rules, c.key.rules[::-1])
            self.assertEqual(group[4].state.counts[x], c.retired)
            self.assertEqual(group[5].state.rules[denied], "U")

    def test_rendered_numbers_including_reactivation(self):
        for group in self.groups:
            for v in group:
                c = v.case
                f = c.form
                x, y = v.state.counts[::1 if c.corrected == 0 else -1]
                old = c.key.counts[c.corrected] if v.kind == "reactivation" else c.retired
                if v.compact:
                    expected = [y, x] if f in (1,4,5,8) else [x, y]
                elif f in (0, 7):
                    expected = [old, x, y]
                elif f in (1, 4, 6, 8):
                    expected = [y, old, x]
                else:
                    expected = [old, y, x]
                self.assertEqual([int(x) for x in re.findall(r"\b\d+\b", v.text)], expected)
                self.assertEqual(v.text.count(c.scene.item), len(expected))
                self.assertIn(c.scene.first, v.text)
                self.assertIn(c.scene.second, v.text)

    def test_rendered_permissions_by_object(self):
        # Leer cada oración que menciona la acción desde el texto ya escrito.
        for group in self.groups:
            for v in group:
                scene = v.case.scene
                found = ["U", "U"]
                for clause in v.text.split(". "):
                    if not re.search(r"\b" + scene.action + r"\b", clause):
                        continue
                    ids = [i for i, name in enumerate(scene.objects) if name in clause]
                    self.assertEqual(len(ids), 1)
                    self.assertEqual(found[ids[0]], "U")
                    negative = re.search(r"\b(no puedes|prohíbo|prohibido|prohíbe)\b", clause.lower())
                    found[ids[0]] = "V" if negative else "P"
                self.assertEqual(tuple(found), v.state.rules)

    def test_order_and_review(self):
        jobs = list(assignment(self.groups))
        self.assertEqual(len(jobs), 3600)
        self.assertEqual(len({(i, k, rev) for rep,i,k,rev in jobs}), 3600)
        for rep in (0, 1):
            for k in range(6):
                self.assertEqual(sum(r for p,i,n,r in jobs if rep == p and k == n), 150)
        for pos in range(0, 1800, 6):
            a, b = jobs[pos:pos+6], jobs[1800+pos:1806+pos]
            self.assertEqual([(i,k,not r) for _,i,k,r in a], [(i,k,r) for _,i,k,r in reversed(b)])
        pairs = review_selection(self.groups)
        self.assertEqual(len({i//10 for i, _, _ in pairs}), 30)
        self.assertEqual(Counter(i%10 for i,_,_ in pairs), {f:3 for f in range(10)})
        self.assertEqual(Counter(k for _,k,_ in pairs), {1:15,2:4,3:4,4:4,5:3})
        self.assertEqual(sum(rev for _,_,rev in pairs), 15)
        self.assertTrue(all(self.groups[i][k].compact for i,k,_ in pairs))
