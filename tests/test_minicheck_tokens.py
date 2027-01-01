import unittest
from types import SimpleNamespace

from src.eval.minicheck_tokens import NO, YES, PROBE, PROBE_IDS, encode_batch, validate_encoder


class MiniCheckTokensTest(unittest.TestCase):
    def test_fragmented_labels_fail(self):
        labels = {s: [i] for s, i in {**YES, **NO}.items()}
        labels[PROBE] = PROBE_IDS
        validate_encoder(labels.__getitem__)
        labels["Yes"] = [337, 261, 269]
        with self.assertRaisesRegex(ValueError, "etiqueta"):
            validate_encoder(labels.__getitem__)

    def test_prompt_has_one_bos_and_complete_assistant_prefix(self):
        base = [1, 92543, 9081, 364, 7666, 92542, 364, 92543, 525, 11353, 364]
        for tokens, valid in ((base, True), ([1] + base, False), (base[:-1], False)):
            def encode(prompts, *, add_special_tokens):
                self.assertFalse(add_special_tokens)
                return [SimpleNamespace(ids=[2] + tokens, attention_mask=[0] + [1]*len(tokens))]

            tok = SimpleNamespace(encode_batch=encode)
            if valid:
                self.assertEqual(encode_batch(tok, ["input"])[0], [[2] + base])
            else:
                with self.assertRaisesRegex(ValueError, "Plantilla"):
                    encode_batch(tok, ["input"])
