import json
from pathlib import Path
import tempfile
import unittest

from src.eval.local_reader import (
    ROOT, Reading, collect_blocks, common_prefix, controls, ensure_private, read_block, write_block,
)
from src.eval.spanish_bank import bank, assignment


class ReaderStateTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"data.state"
            rows = [Reading((None,"V",22,"P")),Reading(None,True)]
            write_block(path,"key",0,rows)
            self.assertEqual(read_block(path,"key",0,2),rows)
            for args in [("other",0,2),("key",1,2),("key",0,1)]:
                with self.assertRaises(ValueError):
                    read_block(path,*args)
            check,data = json.loads(path.read_text())
            data[2][0][0][0] = 4
            path.write_text(json.dumps([check,data]))
            with self.assertRaises(ValueError):
                read_block(path,"key",0,2)
            write_block(path,"key",0,[Reading((2,"P",True,"U"))])
            with self.assertRaises(ValueError):
                read_block(path,"key",0,1)

    def test_prefix_and_storage(self):
        self.assertEqual(len(controls()),10)
        self.assertEqual(common_prefix([list(range(8))+[7],list(range(8))+[6]]),[0,1,2,3])
        with self.assertRaises(ValueError):
            common_prefix([[1],[1]])
        with self.assertRaises(ValueError):
            ensure_private(ROOT/".local"/".."/"registry"/"x")

    def test_restart_no_additional_predictions(self):
        root = ROOT/".local"
        root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            d = Path(tmp)
            groups = bank()
            jobs = list(assignment(groups))[:40]
            calls = []
            def fake(queries):
                calls.append(len(queries))
                return [Reading((1,"U")) for _ in queries]
            a = collect_blocks(groups,jobs[:20],"a",d,fake,False)
            b = collect_blocks(groups,jobs,"a",d,fake,False)
            self.assertEqual(calls, [40,40])
            self.assertEqual(len(a),20)
            self.assertEqual(len(b),40)
            self.assertEqual(b,collect_blocks(groups,jobs,"a",d,None,False))
            with self.assertRaises(ValueError):
                collect_blocks(groups,jobs,"b",d,fake,False)


if __name__ == "__main__":
    unittest.main()
