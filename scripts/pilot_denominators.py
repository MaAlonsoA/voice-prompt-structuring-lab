"""Cuenta entradas que pueden activar los indicadores del piloto v2.

Ejecutar como módulo en el nodo del banco congelado. Solo devuelve conteos,
sin generar textos, llamar a modelos ni modificar las respuestas.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.structurer.invariants import extract_invariants


# Subconjunto exacto que utiliza _deterministic_liec_and_per en el piloto v2.
PER_LABELS = frozenset({
    "no_modifiques", "no_subas", "solo_lectura", "preguntame_antes",
    "prohibido", "nunca_jamas", "do_not",
})


def describe(items: list[dict], *, context: bool = False) -> dict[str, int]:
    texts = [row["raw_text"] for row in items]
    features = [extract_invariants(text) for text in texts]
    result = {
        "items": len(items),
        "distinct_inputs": len(set(texts)),
        "long_inputs": sum(len(text.split()) >= 80 for text in texts),
    }
    if context:
        result.update(
            deictic_inputs=sum(bool(x.deictic_anchors) for x in features),
            unchanged_reference_prompts=sum(row["raw_text"] == row["gold_rewrite"] for row in items),
        )
    else:
        result.update(
            permission_inputs=sum(bool(PER_LABELS.intersection(x.prohibition_cues)) for x in features),
            literal_inputs=sum(bool(x.literals) for x in features),
            critical_inputs=sum(any(u["critical"] for u in row["active_units"]) for row in items),
            retraction_inputs=sum(bool(row.get("superseded_units")) for row in items),
            retraction_units=sum(len(row.get("superseded_units", [])) for row in items),
            active_units=sum(len(row["active_units"]) for row in items),
            critical_units=sum(sum(bool(u["critical"]) for u in row["active_units"]) for row in items),
        )
    return result


def summarize(bench: dict) -> dict:
    primary, follow = bench["primary"], bench["blind_ctx"]
    return {
        "primary_public": describe([i for i in primary if i["source"] != "private_spoken_corpus"]),
        "primary_private": describe([i for i in primary if i["source"] == "private_spoken_corpus"]),
        "context_public": describe([i for i in follow if i["source"] == "canard"], context=True),
        "context_private": describe([i for i in follow if i["source"] == "private_recovered_ctx"], context=True),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache_dir", type=Path)
    path = parser.parse_args().cache_dir / "gate1_bench_frozen_v2.json"
    print(json.dumps(summarize(json.loads(path.read_text(encoding="utf-8"))), indent=2))
