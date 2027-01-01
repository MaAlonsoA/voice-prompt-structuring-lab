import unittest

from src.eval.identity_audit import Probe, compare, paired_labels, self_check, surface


class IdentityTests(unittest.TestCase):
    def test_blind_order_and_cells(self):
        rows = [Probe(i//2, "public", doc, "x") for i, doc in enumerate(("x", "!x", "c", "d"))]
        right = ["x!", "y", "x", "z"]
        calls = []

        def check(pairs):
            calls.append(pairs)
            return [int(claim in doc) for doc, claim in pairs]

        out = compare(rows, right, check)
        self.assertEqual(len(calls), 2)
        for j in range(0, 8, 2):
            self.assertEqual(calls[0][j:j+2], calls[1][j:j+2][::-1])
        self.assertEqual([out["all"][k] for k in ("both", "left_only", "right_only", "neither")], [1]*4)
        self.assertEqual(out["all"]["items"], 2)
        self.assertEqual(out["all"]["left_literal_alarm"], 0)

    def test_position_change_is_separate(self):
        out = compare([Probe(0, "private", "x", "x")], ["y"], lambda _: [1, 0])
        self.assertEqual(out["all"]["unstable"], 1)
        self.assertEqual(out["all"]["left_only"], 0)
        with self.assertRaises(ValueError):
            paired_labels([], [("x", "x")], lambda _: [])

    def test_forms_and_replay(self):
        self.assertEqual(surface("Write a play."), "instruction_opener")
        self.assertEqual(surface("Do you agree? "), "question_mark")
        self.assertEqual(surface("The sky is blue."), "other")
        probe = Probe(1, "public", "Longer text. Write a play.", "Write a play.")
        out = self_check([probe], lambda pairs: [int(x == y) for x,y in pairs], 1)
        self.assertEqual(out["replay_difference"], 0)
        self.assertEqual(out["all"]["left_literal_alarm"], 1)
        self.assertEqual(out["all"]["right_literal_alarm"], 0)
        self.assertEqual(out["form"]["instruction_opener"]["n"], 1)
