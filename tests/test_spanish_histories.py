from copy import deepcopy
import gzip
import json
import unittest
from unittest.mock import patch
from hashlib import sha256

from scripts import count_spanish_histories as histories


def node(key, parent, author, role, *children, text="Prueba de contexto"):
    return dict(message_id=key, parent_id=parent, user_id=author, role=role, replies=children,
                message_tree_id=None, deleted=False, synthetic=False, review_result=True,
                lang="es", text=text, tree_state="ready_for_export")


def example():
    a = node("first", "answer", "a", "prompter", node("last", "first", "b", "assistant"),
             text="palabra "*80)
    b = node("second", "answer", "c", "prompter")
    answer = node("answer", "root", "b", "assistant", a,b)
    return dict(message_tree_id="root", prompt=node("root", None, "a", "prompter", answer),
                tree_state="ready_for_export")


class PublicHistories(unittest.TestCase):
    def test_grouping_and_role(self):
        data = histories.inventory([example()])
        self.assertEqual(data["user_followup"]["messages"], 2)
        self.assertEqual(data["user_followup"]["trees"], 1)
        self.assertEqual(data["same_contributor"]["messages"], 1)
        self.assertEqual(data["same_contributor_long_with_reply"]["messages"], 1)
        self.assertEqual(data["archive"]["nested_missing_tree_id"], 5)
        self.assertNotIn("palabra", json.dumps(data))

    def test_missing_ancestor_drops_descendants(self):
        for attr, bad in [("lang","en"), ("deleted",True), ("review_result",None),
                          ("synthetic",True), ("text","    ")]:
            tree = example()
            tree["prompt"]["replies"][0][attr] = bad
            data = histories.inventory([tree])
            self.assertEqual(data["root"]["trees"], 1)
            self.assertEqual(data["user_followup"]["trees"], 0)

    def test_malformed_tree(self):
        for attr, bad in [("message_tree_id","bad"), ("parent_id","bad"), ("role","prompter")]:
            tree = example()
            tree["prompt"]["replies"][0][attr] = bad
            with self.assertRaises(ValueError):
                histories.inventory([tree])
        with self.assertRaises(ValueError):
            histories.inventory([example(), example()])

    def test_flat_recount(self):
        rows = []
        def append(n):
            n["message_tree_id"] = "root"
            for child in n.pop("replies"):
                append(child)
            rows.append(n)
        append(example()["prompt"])
        data = histories.inventory([example()])
        archived = gzip.compress("\n".join(json.dumps(r) for r in rows).encode())
        with patch.object(histories, "FLAT_SHA", sha256(archived).hexdigest()):
            histories.verify_flat(archived, data)
            bad = deepcopy(data)
            bad["user_followup"]["trees"] += 1
            with self.assertRaises(ValueError):
                histories.verify_flat(archived, bad)
