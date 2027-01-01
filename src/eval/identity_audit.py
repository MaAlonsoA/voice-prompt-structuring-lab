"""ADR-005: pautas de error de MiniCheck en el piloto v2. Solo salen agregados."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import random
import re
from typing import Callable

from scripts.verify_gate1_cache import ARMS, VARIANTS, verify

Pair = tuple[str, str]
Score = Callable[[list[Pair]], list[int]]
_VERBS = frozenset("""
add analyze answer avoid build calculate change choose classify compare complete compose
consider convert count create define describe develop discuss do draft ensure explain
find format generate give identify imagine include keep limit list make mention name
note organize output pick please present produce provide recommend remove replace respond
return rewrite select show start state suggest summarize take tell translate use write
""".split())


@dataclass(frozen=True)
class Probe:
    item: int
    source: str
    document: str
    fragment: str


def surface(text: str) -> str:
    if text.rstrip().endswith("?"):
        return "question_mark"
    token = re.match(r"[a-z]+", text.strip().lower())
    return "instruction_opener" if token and token.group() in _VERBS else "other"


def paired_labels(left: list[Pair], right: list[Pair], score: Score):
    """El clasificador no recibe origen ni posición. Repetir ambos órdenes por par."""
    if len(left) != len(right) or not left:
        raise ValueError("Pares incompletos")
    rng = random.Random(42)
    indices = list(range(len(left)))
    rng.shuffle(indices)
    swap = [rng.randrange(2) for _ in indices]
    results = []
    for reverse in (0, 1):
        inputs = []
        for i in indices:
            pair = (left[i], right[i])
            inputs.extend(pair[::-1] if swap[i] ^ reverse else pair)
        labels = score(inputs)
        if len(labels) != len(inputs) or not all(v in (0, 1) for v in labels):
            raise ValueError("Etiquetas incompletas")
        by_index = [None] * len(indices)
        for j, i in enumerate(indices):
            a, b = labels[2*j:2*j+2]
            by_index[i] = (b, a) if swap[i] ^ reverse else (a, b)
        results.append(by_index)
    return list(zip(*results))


def summarize_pairs(probes: list[Probe], other_docs: list[str], labels: list, indices) -> dict:
    """Las celdas se refieren a respaldo. Una etiqueta inestable queda aparte."""
    out = dict(n=0, items=0, unstable=0, both=0, neither=0, left_only=0, right_only=0,
               left_literal=0, left_literal_alarm=0, right_literal=0, right_literal_alarm=0,
               identical_docs=0, left_alarm_items=0, right_alarm_items=0, changed_wording=0)
    items, fail_a, fail_b = set(), set(), set()
    for i in indices:
        p = probes[i]
        items.add(p.item)
        out["n"] += 1
        out["identical_docs"] += int(p.document == other_docs[i])
        out["changed_wording"] += int(p.document != other_docs[i])
        first, second = labels[i]
        if first != second:
            out["unstable"] += 1
            continue
        a, b = first
        out[(("neither", "right_only"), ("left_only", "both"))[a][b]] += 1
        for key, doc, label, failures in (("left", p.document, a, fail_a), ("right", other_docs[i], b, fail_b)):
            if not label:
                failures.add(p.item)
            if p.fragment in doc:
                out[key+"_literal"] += 1
                out[key+"_literal_alarm"] += 1 - label
    out.update(items=len(items), left_alarm_items=len(fail_a), right_alarm_items=len(fail_b))
    return out


def compare(probes: list[Probe], other_docs: list[str], score: Score, *, describe=False, lengths=None) -> dict:
    if len(other_docs) != len(probes) or any(not p.fragment for p in probes):
        raise ValueError("Falta un documento o una unidad")
    labels = paired_labels([(p.document, p.fragment) for p in probes],
                            [(d, p.fragment) for d, p in zip(other_docs, probes)], score)
    def subset(indices):
        return summarize_pairs(probes, other_docs, labels, indices)
    result = {"all": subset(range(len(probes)))}
    if describe:
        result["source"] = {name: subset(i for i, p in enumerate(probes) if p.source == name)
                            for name in sorted({p.source for p in probes})}
        result["form"] = {name: subset(i for i, p in enumerate(probes) if surface(p.fragment) == name)
                          for name in ("question_mark", "instruction_opener", "other")}
        sizes = lengths if lengths is not None else [len(p.fragment) for p in probes]
        result["length"] = {name: subset(i for i, size in enumerate(sizes) if (size > 550) == clipped)
                            for name, clipped in (("whole", False), ("clipped", True))}
    else:
        result["edited"] = subset(i for i, p in enumerate(probes) if p.document != other_docs[i])
    return result


def self_check(probes: list[Probe], score: Score, expected_alarms: int | None):
    # La ventana de 550 caracteres solo afecta al fragmento en la petición.
    # La comparación de identidad usa su versión completa admisible en ambos lados.
    fixed = [Probe(p.item, p.source, p.document, p.fragment[:550]) for p in probes]
    replay = score([(p.document, p.fragment) for p in fixed])
    if len(replay) != len(fixed):
        raise ValueError("Reproducción incompleta")
    report = compare(fixed, [p.fragment for p in fixed], score, describe=True, lengths=[len(p.fragment) for p in probes])
    report["verbatim_full_fragments"] = sum(p.fragment in p.document for p in probes)
    report["verbatim_replay_alarms"] = sum(p.fragment in p.document and not value
                                             for p, value in zip(probes, replay))
    report["inputs_over_550"] = sum(len(p.fragment) > 550 for p in probes)
    report["inputs_over_3000"] = sum(len(p.document) > 3000 for p in probes)
    report["replay_alarms"] = len(replay) - sum(replay)
    if expected_alarms is not None:
        report["original_alarms"] = expected_alarms
        report["replay_difference"] = report["replay_alarms"] - expected_alarms
    return report


def run(cache: Path, pilot: Path, output: Path):
    from src.eval.gate1_runner import _first_two_sentences, _load_lm, _score_minicheck_batch, _split_claims
    from src.eval.minicheck_tokens import MODEL

    verify(cache)
    read = lambda p: json.loads(p.read_text(encoding="utf-8"))
    bench = read(cache / "gate1_bench_frozen_v2.json")
    gens = read(cache / "gate1_generations.json")
    ctx = read(cache / "gate1_blind_ctx_v2.json")
    scores = read(pilot)
    tok, model = _load_lm(MODEL, trust_remote_code=True)

    def score(pairs):
        return [int(x > .5) for x in _score_minicheck_batch(tok, model, pairs)]

    if score([("The train arrived early.", "The train arrived early."),
              ("The train arrived early.", "The train arrived late.")]) != [1, 0]:
        raise ValueError("Fallaron los controles del verificador")

    def source(row):
        return "private" if row["source"] in ("private_spoken_corpus", "private_recovered_ctx") else "public"

    def units(split: str):
        return [Probe(i, source(row) if split == "primary" else row["source"], row["raw_text"], u["text"])
                for i, row in enumerate(bench[split]) for u in row["active_units"]]

    clean, active = units("clean_ctrl"), units("primary")
    hir = [Probe(i, source(row), row["raw_text"], claim)
           for i, row in enumerate(bench["primary"]) for claim in _split_claims(row["raw_text"])]
    oracle = [Probe(i, source(row), row["answers"]["oracle_gold"],
                    _first_two_sentences(row["answers"]["oracle_gold"])) for i, row in enumerate(ctx)]
    if not all(p.fragment in p.document for p in clean) or (len(clean), len(active), len(hir), len(oracle)) != (59, 368, 391, 60):
        raise ValueError("Control de identidad desalineado")
    output.parent.mkdir(exist_ok=True, parents=True)
    result = {"complete": 0, "identity": {}, "arms": {}}

    def save():
        tmp = output.with_suffix(".tmp")
        tmp.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
        tmp.replace(output)

    for name, probes, metric in (("clean", clean, "CODR"), ("raw", hir, "HIR"), ("reference", oracle, None)):
        expected = scores["arms"]["A0_RAW"][metric]["events"] if metric else None
        report = self_check(probes, score, expected)
        result["identity"][name] = report
        save()
        print("[IDENTITY]", name, json.dumps(report["all"]), flush=True)

    # La referencia es la misma que en la evaluación original.
    result["context_replay"] = {}
    for name in VARIANTS:
        labels = score([(row["answers"][name], p.fragment) for row, p in zip(ctx, oracle)])
        result["context_replay"][name] = {
            "events": sum(labels), "original": scores["context"][name]["agreement"]["events"]}
    save()

    for arm in ARMS:
        result["arms"][arm] = {}
        for split, metric, probes in (("clean_ctrl", "CODR", clean), ("primary", "AIR", active)):
            docs = [gens[arm][split][p.item] for p in probes]
            original = scores["arms"][arm][metric]
            labels = score([(d, p.fragment) for d, p in zip(docs, probes)])
            events = sum(labels) if metric == "AIR" else len(labels) - sum(labels)
            report = {"replay_events": events, "original_events": original["events"],
                      "replay_difference": events - original["events"]}
            if arm != "A0_RAW":
                report.update(compare(probes, docs, score))
            result["arms"][arm][metric] = report
        save()
        print("[REPLAY]", arm, [v["replay_difference"] for v in result["arms"][arm].values()], flush=True)
    result["complete"] = 1
    save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--pilot", type=Path, default=Path("registry/gate1_pilot_v2.json"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    os.environ["HF_HUB_OFFLINE"] = "1"
    if args.out.resolve().is_relative_to(args.cache_dir.resolve()) or args.out.exists():
        parser.error("Se requiere una salida nueva fuera de la caché original")
    run(args.cache_dir, args.pilot, args.out)
