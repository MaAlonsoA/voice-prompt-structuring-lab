import hashlib
import json
import unittest

from scripts.count_audio_traces import summarize


class TraceTests(unittest.TestCase):
    def test_turns_not_calls_and_overlapping_labels(self):
        x = dict(turn_id=1, input_text="aviso "*80, required_function_call=[{"id":1},{"id":2}],
                 categories=["ambiguous_entity", "implicit_correction"])
        y = dict(turn_id=2, input_text="prueba", required_function_call=None, categories=[])
        blob = json.dumps([x,y]).encode()
        self.assertEqual(summarize(blob, hashlib.sha256(blob).hexdigest()), {
            "turns":2, "required_call":1, "implicit_correction":1,
            "ambiguous_entity":1, "long_80":1, "max_words":80,
        })
        with self.assertRaises(ValueError):
            summarize(blob, "bad")
        repeated = json.dumps([x,x]).encode()
        with self.assertRaises(ValueError):
            summarize(repeated, hashlib.sha256(repeated).hexdigest())
