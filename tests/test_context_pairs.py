from copy import deepcopy
import unittest

from scripts.count_context_pairs import bounded, inventory, stream


def tree(name):
    def row(uid,mid,parent):
        return dict(role="assistant" if parent else "prompter",message_id=mid,parent_id=parent,
                    lang="es",deleted=False,synthetic=False,review_result=True,user_id=uid,
                    text="Un ejemplo de mensaje de prueba para el caso "+mid,replies=[])
    root = row("r"+name,name,None)
    root["replies"] = [row(tag+name,tag+name,name) for tag in "ab"]
    return dict(message_tree_id=name,prompt=root,tree_state="ready_for_export")


class ContextPairsTest(unittest.TestCase):
    def test_denominators(self):
        items = [tree(str(i)) for i in range(6)]
        items[1]["prompt"]["user_id"] = "r0"
        items[2]["prompt"]["replies"][1]["user_id"] = "r2"
        items[3]["prompt"]["replies"][0]["deleted"] = True
        items[4]["prompt"]["replies"][0]["text"] = "breve"
        reply = items[5]["prompt"]["replies"][0]
        turn = deepcopy(tree("next")["prompt"])
        turn["parent_id"] = reply["message_id"]
        reply["replies"].append(turn)
        d = inventory(items)
        self.assertEqual(d["two_replies"]["trees"],5)
        self.assertEqual(d["bounded"]["trees"],4)
        self.assertEqual(d["disjoint_roots"]["root_authors"],2)
        self.assertEqual(d["disjoint_roots"]["with_followup"],1)
        self.assertEqual(d["disjoint_roots"]["distinct_texts"],6)
        self.assertEqual(d,inventory(items[::-1]))

    def test_duplicates(self):
        a,b = tree("a"),tree("b")
        b["prompt"]["replies"][0]["text"] = " "+a["prompt"]["text"].upper()+" "
        self.assertEqual(inventory([a,b])["disjoint_roots"]["trees"],1)
        b["prompt"]["replies"][1]["text"] = b["prompt"]["replies"][0]["text"].lower()
        self.assertEqual(inventory([a,b])["two_replies"]["trees"],1)
        with self.assertRaises(ValueError):
            inventory([a,a])
        with self.assertRaises(ValueError):
            list(stream(b""))

    def test_filter(self):
        self.assertFalse(bounded({"text":"esto sirve de prueba <|im_end|>"},4))
        self.assertFalse(bounded({"text":"uno dos tres www.example.invalid"},4))
        self.assertTrue(bounded({"text":"uno dos tres cuatro"},4))
