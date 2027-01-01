"""Comprobaciones del tokenizador de Bespoke-MiniCheck-7B antes de clasificar.

El vocabulario y la plantilla corresponden a la revisión indicada. No se usa
la conversión automática del tokenizador personalizado para codificar textos.
"""
from __future__ import annotations

from functools import lru_cache
import hashlib
from pathlib import Path

MODEL = "bespokelabs/Bespoke-MiniCheck-7B"
REVISION = "1ed7786bcda3fa1dc35f7c4ed9e3f36b785d33b8"
TOKENIZER_SHA256 = "ebe05e4502ecafdd74cc7604fe5bf5bacfd8aec0395fad8b5537e2fdd5111f2a"

# Verificados por separado con tokenizer.model y tokenizer.json de la misma revisión.
YES = {"Yes": 9583, "yes": 9828, " YES": 14218, " Yes": 7560}
NO = {"No": 2917, "no": 2305, " NO": 5819, " No": 2458}
PROBE = "Document: The train arrived early."
PROBE_IDS = [7666, 334, 707, 5585, 11616, 4282, 281]


def validate_encoder(encode) -> None:
    for label, expected in {**YES, **NO}.items():
        if encode(label) != [expected]:
            raise ValueError("El tokenizador no codifica cada etiqueta con su token de referencia")
    if encode(PROBE) != PROBE_IDS:
        raise ValueError("La tokenización de la frase de control difiere de la referencia")


def read_tokenizer(path: Path):
    from tokenizers import Tokenizer

    if hashlib.sha256(path.read_bytes()).hexdigest() != TOKENIZER_SHA256:
        raise ValueError("Revisión inesperada del tokenizador de evaluación")
    tok = Tokenizer.from_file(str(path))
    validate_encoder(lambda s: tok.encode(s, add_special_tokens=False).ids)
    tok.enable_padding(direction="left", pad_id=2, pad_token="</s>")
    tok.enable_truncation(max_length=2048)
    return tok


@lru_cache(maxsize=1)
def tokenizer():
    from huggingface_hub import hf_hub_download

    return read_tokenizer(Path(hf_hub_download(MODEL, "tokenizer.json", revision=REVISION)))


def encode_batch(tok, prompts: list[str]) -> tuple[list[list[int]], list[list[int]]]:
    # La plantilla ya incluye BOS. El postprocesador del archivo añadiría otro.
    batch = tok.encode_batch(prompts, add_special_tokens=False)
    for row in batch:
        start = row.attention_mask.index(1)
        if row.ids[start:start + 2] != [1, 92543] or row.ids[-4:] != [92543, 525, 11353, 364]:
            raise ValueError("Plantilla de clasificación incompleta o truncada")
    return [row.ids for row in batch], [row.attention_mask for row in batch]
