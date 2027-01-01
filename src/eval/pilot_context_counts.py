"""Desglose descriptivo del evaluador del piloto v2 sobre respuestas ya guardadas.

No se regeneran dictados, reconstrucciones ni respuestas. Requiere el modelo
del evaluador en la caché del nodo. Solo permite exportar conteos agregados.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from src.eval.metrics import exact_mcnemar_pvalue, holm_bonferroni

VARIANTS = ("direct_raw", "blind_free", "blind_a3_guarded", "blind_a3_qwen4_guarded", "lightctx_a3")


def count_paired(records: list[dict], labels: dict[str, list[int]], original: dict) -> dict:
    """Verifica concordancias globales y Holm antes de separar pares por exposición."""
    n = len(records)
    if n == 0 or original["n_total"] != n:
        raise ValueError("Número de seguimientos incompatible")
    for v in VARIANTS:
        if len(labels[v]) != n or not all(y in (0, 1) for y in labels[v]):
            raise ValueError("Etiquetas binarias incompletas")
        if round(sum(labels[v]) / n, 4) != original[v]["RRA"]["mean"]:
            raise ValueError("Los aciertos agregados difieren de la evaluación original")
    raw = labels["direct_raw"]
    stats = {}
    p_values = []
    for v in VARIANTS[1:]:
        def paired(indices):
            cells = {"both": 0, "neither": 0, "raw_only": 0, "variant_only": 0}
            for i in indices:
                key = (("neither", "variant_only"), ("raw_only", "both"))[raw[i]][labels[v][i]]
                cells[key] += 1
            return cells
        changed = [i for i, x in enumerate(records) if x["prompts"][v] != x["prompts"]["direct_raw"]]
        all_cells = paired(range(n))
        stats[v] = {"all": all_cells, "modified": paired(changed)}
        p_values.append(exact_mcnemar_pvalue(all_cells["raw_only"], all_cells["variant_only"]))
    for v, p in zip(VARIANTS[1:], holm_bonferroni(p_values)):
        if round(p, 4) != original[v]["p_value_holm"]:
            raise ValueError("La corrección de Holm difiere de la evaluación original")
    return stats


def evaluate(cache_dir: Path, aggregate: Path) -> dict:
    os.environ["HF_HUB_OFFLINE"] = "1"
    from src.eval.gate1_runner import _first_two_sentences, _load_lm, _score_minicheck_batch

    records = json.loads((cache_dir / "gate1_blind_ctx_v2.json").read_text(encoding="utf-8"))
    original = json.loads(aggregate.read_text(encoding="utf-8"))["blind_ctx"]
    tok, model = _load_lm("bespokelabs/Bespoke-MiniCheck-7B", trust_remote_code=True)
    labels = {}
    for v in VARIANTS:
        pairs = [(r["answers"][v], _first_two_sentences(r["answers"]["oracle_gold"])) for r in records]
        labels[v] = [int(p > 0.5) for p in _score_minicheck_batch(tok, model, pairs)]
    return count_paired(records, labels, original)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache_dir", type=Path)
    parser.add_argument("aggregate", type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.cache_dir, args.aggregate), indent=2))
