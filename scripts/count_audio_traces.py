"""Inventario de las trazas de AudioAgentBench. No descarga audio ni ejecuta herramientas."""
from __future__ import annotations

import hashlib
import json
import urllib.request

SOURCES = {
    "conversation": ("4bcfffab73123fb815b21642b0a34cb14b1ac7cb",
                  "009cf724831a2e4071d1c10d4dbec9303dc72abb676b27397d150307e02a8554"),
    "appointment": ("f8ca44bf67ffb0c19cce007a54a2c623571c80a1",
                  "c6ecb7dd0a4dcac49ff4d30d2f13c26eaebccf0171a913e43e24f211f9e9eaf1"),
    "assistant": ("7d8464ca6a73b490f23be0a51feb3cb3656cc107",
                  "88e13c491556dd7f0e50259f040b228c8109dede257bf0d260a822160ae1a336"),
    "event": ("a5ffed27e088e2d93c7aa114a11dcf4ea484290d",
                  "9e168e641a3ad8e0acf55f98b96acbfa92f4e9c6b3dca000ce91725a58fc872c"),
    "grocery": ("1da5532ca0f0e958c5004909c003cef681f5b828",
                  "f2e2290ba2515cf2743c9c7def92d8c3db0ee36a314d743fdfce7f4edd1589cc"),
    "product": ("550c5a0bb0239cfe431c960cd8dac46f932839d2",
                  "bf305dbe55a920efd961e82d1e17f67b7e460dc11b2373876e6914b28bd9e57d"),
}


def summarize(data, expected):
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Archivo de turnos distinto de la revisión fijada")
    rows = json.loads(data)
    if not rows or len(set(r["turn_id"] for r in rows)) != len(rows):
        raise ValueError("Faltan turnos o hay turnos duplicados")
    return {
        "turns": len(rows),
        "required_call": sum(bool(r["required_function_call"]) for r in rows),
        "implicit_correction": sum("implicit_correction" in r["categories"] for r in rows),
        "ambiguous_entity": sum("ambiguous_entity" in r["categories"] for r in rows),
        "long_80": sum(len(r["input_text"].split()) >= 80 for r in rows),
        "max_words": max(len(r["input_text"].split()) for r in rows),
    }


def count():
    results = {}
    for task, (revision, expected) in SOURCES.items():
        url = (f"https://huggingface.co/datasets/arcada-labs/{task}-bench/"
               f"resolve/{revision}/benchmark/turns.json")
        with urllib.request.urlopen(url, timeout=60) as response:
            results[task] = summarize(response.read(), expected)
    return results


if __name__ == "__main__":
    print(json.dumps(count(), indent=2))
