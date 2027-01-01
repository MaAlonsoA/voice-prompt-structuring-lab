from contextlib import redirect_stdout
from dataclasses import replace
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.eval.concurrency_replay import plan, report, run
from src.eval.stability_runner import structured_observation
from src.structurer import segment_into_clauses


class ConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.texts = ["Revisa las tarifas, entrega un resumen mañana.", "eh prepara el calendario, conserva el formato"]
        self.items = [{"raw_text":t, "source":"test"} for t in self.texts]

    def test_orders_and_same_inputs(self):
        schedule = list(plan(self.texts))
        self.assertEqual(schedule, list(plan(self.texts)))
        self.assertEqual(len(schedule), 24)
        first = [k.split("_")[0] for k, _, _ in schedule[::2] if "_r" in k]
        self.assertEqual(first.count("one"), 5)
        self.assertEqual(first.count("four"), 5)
        self.assertNotEqual(schedule[2][1], schedule[4][1])
        for a,b in zip(schedule[::2],schedule[1::2]):
            self.assertEqual(a[0].split("_")[1], b[0].split("_")[1])
            self.assertEqual(a[2], b[2])
            self.assertNotEqual(a[1], b[1])

    def test_crossed_model_calls(self):
        class Fake:
            A3_SYSTEM_PROMPT = "extraer"
            _extract_json_obj = staticmethod(lambda t: None)
        batches = []
        def mock(prompts, structured, *, workers):
            self.assertTrue(structured)
            batches.append((len(prompts), workers))
            for _ in prompts:
                yield "nada",False
        with TemporaryDirectory() as t, redirect_stdout(io.StringIO()):
            target = Path(t)/"out.json"
            final = run(self.items, mock, Fake, target)
            self.assertEqual(json.loads(target.read_text()), final)
        self.assertEqual(final["complete"], 1)
        self.assertEqual(final["paired_eos"]["a3_called"]["n"], 1)
        self.assertEqual(final["one"]["repeats"]["all"]["csa_pairs"], 90)
        self.assertEqual(final["four"]["repeats"]["all"]["csa_pairs"], 90)
        self.assertEqual((final["one_first"], final["four_first"]), (5,5))
        self.assertEqual(batches.count((1,1)),10)
        self.assertEqual(batches.count((1,4)),10)
        self.assertEqual(batches.count((2,4)),2)
        self.assertEqual(batches.count((2,1)),2)

    def test_incomplete_or_different_route(self):
        first, second = [k for k,_,_ in list(plan(self.texts))[:2]]
        row = [structured_observation(t,segment_into_clauses(t),None) for t in self.texts]
        self.assertEqual(report(self.items,{first:row})["complete"], 0)
        for completed in ({second:row}, {first:row[:-1]}, {first:row,second:[replace(row[0],called=False),row[1]]}):
            with self.assertRaises(ValueError):
                report(self.items, completed)
