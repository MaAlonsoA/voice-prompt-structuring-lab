"""Verifica los emparejamientos del piloto v2 en el nodo de cálculo sin exportar textos.

Solo se publican conteos agregados. No invoca modelos ni decide el paso a otra fase.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re


ARMS = (
    "A0_RAW", "A1_LEXICAL_ONLY", "A2_MUESLI_V15", "A2_FREE_QWEN35_4B",
    "A3_QWEN35_4B", "A3_QWEN35_9B", "A3_QWEN4_35B_A3B_4BIT", "A3_ALT_FAMILY",
)
VARIANTS = (
    "direct_raw", "blind_free", "blind_a3_guarded", "blind_a3_qwen4_guarded", "lightctx_a3",
)


def _require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def count_dialogues(items: list[dict], queries) -> dict[str, int]:
    """Recupera grupos públicos solo si coinciden pregunta e historial del piloto."""
    lookup = defaultdict(set)
    for row in queries:
        match = re.fullmatch(r"q_validation_(.+)_q#(\d+)", row["id"])
        if not match:
            continue
        history = row["history"].strip()
        sentences = [s.strip() for s in re.split(r"(?<=[.?!])\s+", history) if s.strip()]
        # Replica la vista recortada del banco v2. Una colisión queda sin asignar.
        texts = tuple(s[:500] for s in sentences[-4:]) if len(sentences) >= 2 else (history[:800],)
        lookup[(row["text"].strip(), texts)].add(match[1])
    groups = []
    unresolved = 0
    for item in items:
        if item["source"] != "canard":
            continue
        hits = lookup.get((item["raw_text"], tuple(x["text"] for x in item["history"])), set())
        if len(hits) == 1:
            groups.append(next(iter(hits)))
        else:
            unresolved += 1
    return {"matched": len(groups), "distinct_dialogues": len(set(groups)), "unresolved": unresolved}


def exposure(items: list[dict], records: list[dict]) -> dict:
    """Compara cadenas completas. Un cambio de respuesta no implica un error."""
    _require([r["id"] for r in records] == [i["id"] for i in items], "Contextos desalineados")
    by_variant = {}
    for variant in VARIANTS:
        counts = {}
        for source in ("canard", "private_recovered_ctx", "multichallenge"):
            subset = [(i, r) for i, r in zip(items, records) if i["source"] == source]
            if not subset:
                continue
            changed = [i for i, r in subset if r["prompts"][variant] != i["raw_text"]]
            counts[source] = {
                "n": len(subset),
                "changed": len(changed),
                "unique_history_windows_changed": len({json.dumps(i["history"], sort_keys=True) for i in changed}),
                "same_prompt_different_answer": sum(
                    r["prompts"][variant] == i["raw_text"]
                    and r["answers"][variant] != r["answers"]["direct_raw"] for i, r in subset
                ),
            }
        by_variant[variant] = counts
    return by_variant


def verify(cache_dir: Path) -> dict:
    def read(name: str):
        return json.loads((cache_dir / name).read_text(encoding="utf-8"))

    bench = read("gate1_bench_frozen_v2.json")
    previous = read("gate1_bench_frozen.json")
    gens = read("gate1_generations.json")
    ctx = read("gate1_blind_ctx_v2.json")
    det = read("gate1_determinism_v2.json")
    gold = read("private_gold_adjudication.json")
    result = {"unchanged": {}, "context_unchanged": {}, "source_counts": {}}
    for split, expected in (("primary", 150), ("clean_ctrl", 30), ("blind_ctx", 60)):
        items = bench[split]
        _require(len(items) == expected, "Tamaño del banco incorrecto")
        ids = [row["id"] for row in items]
        _require(len(set(ids)) == expected, "Identificadores duplicados")
        sources = (
            "dictation_disfluency_en", "disfl_qa", "ifeval_injected_repair",
            "private_spoken_corpus", "dictation_disfluency_en_clean", "ifeval_clean",
            "canard", "private_recovered_ctx", "multichallenge",
        )
        counts = {s: sum(x["source"] == s for x in items) for s in sources}
        _require(sum(counts.values()) == expected, "Fuente desconocida")
        result["source_counts"][split] = {s: n for s, n in counts.items() if n}
        raw = [x["raw_text"] for x in items]
        _require(all(isinstance(x, str) and x.strip() for x in raw), "Entrada vacía")
        if split == "blind_ctx":
            _require(ids == [x["id"] for x in ctx], "Contextos desalineados")
            _require(ids == gens["A2_FREE_QWEN35_4B"]["blind_ids"], "A2 desalineado")
            for variant in VARIANTS:
                texts = [row["prompts"][variant] for row in ctx]
                _require(all(isinstance(x, str) for x in texts), "Salida de contexto inválida")
                result["context_unchanged"][variant] = sum(a == b for a, b in zip(raw, texts))
            _require(result["context_unchanged"]["direct_raw"] == expected, "Control de contexto alterado")
            result["exposure"] = exposure(items, ctx)
            for arm, field, variant in (
                ("A2_FREE_QWEN35_4B", "blind_free", "blind_free"),
                ("A3_QWEN4_35B_A3B_4BIT", "blind_a3_qwen4_guarded", "blind_a3_qwen4_guarded"),
            ):
                _require(gens[arm][field] == [x["prompts"][variant] for x in ctx], "Caché de contexto incompatible")
            continue

        _require(raw == [x["raw_text"] for x in previous[split]], "Banco previo y actual desalineados")
        _require(raw == gens["A0_RAW"][split], "El control en bruto fue alterado")
        result["unchanged"][split] = {}
        for arm in ARMS:
            outputs = gens[arm][split]
            _require(len(outputs) == expected and all(isinstance(x, str) for x in outputs), "Salidas incompletas")
            result["unchanged"][split][arm] = sum(a == b for a, b in zip(raw, outputs))

    priv = [x for x in bench["primary"] if x["source"] == "private_spoken_corpus"]
    follow = [x for x in bench["blind_ctx"] if x["source"] == "private_recovered_ctx"]
    result["private_unique_histories"] = len({json.dumps(x["history"], sort_keys=True) for x in follow})
    result["private_overlap"] = len({x["raw_text"] for x in follow} & {x["raw_text"] for x in priv})
    _require({x["id"] for x in priv} == set(gold["private_items"]), "Referencias privadas desalineadas")
    _require(all(gold["private_items"][x["id"]]["active_units"] == x["active_units"] for x in priv),
             "Unidades de referencia incompatibles")
    result["reference_parse_ok"] = sum(bool(x["parse_ok"]) for x in gold["private_items"].values())
    result["private_with_retractions"] = sum(bool(x["superseded_units"]) for x in priv)
    _require(all(len(det[key]) == 30 for key in ("eos_a3", "csa_a3", "eos_free")), "Repeticiones incompletas")
    result["determinism"] = {key: sum(det[key]) / 30 for key in ("eos_a3", "csa_a3", "eos_free")}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache_dir", type=Path)
    parser.add_argument("--public-queries", action="store_true", help="Usar la caché local de CANARD")
    args = parser.parse_args()
    report = verify(args.cache_dir)
    if args.public_queries:
        import os
        os.environ["HF_HUB_OFFLINE"] = "1"
        from datasets import load_dataset
        queries = load_dataset("DeepPavlov/canard", "queries", split="validation")
        rows = json.loads((args.cache_dir / "gate1_bench_frozen_v2.json").read_text(encoding="utf-8"))
        report["public_groups"] = count_dialogues(rows["blind_ctx"], queries)
    print(json.dumps(report, ensure_ascii=False, indent=2))
