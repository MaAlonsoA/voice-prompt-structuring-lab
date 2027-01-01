"""ADR-007. Diagnóstico de coincidencias del piloto con las salidas congeladas."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import random
import re

from scripts.pilot_denominators import PER_LABELS
from scripts.verify_gate1_cache import ARMS, VARIANTS, verify
from src.eval.pilot_guard_metrics import _deterministic_dcr, _deterministic_liec_and_per
from src.structurer.invariants import extract_invariants, literal_present, normalize_for_match

REASONS = ("substring", "case_only", "decimal", "other_normalization")
STATUS = ("active", "superseded_only", "unresolved")


def bounded(literal, text):
    # Contrastar solo los extremos que forman parte de una palabra.
    if not literal:
        return False
    left = r"(?<!\w)" if re.match(r"\w", literal[0]) else ""
    right = r"(?!\w)" if re.match(r"\w", literal[-1]) else ""
    if literal.startswith("--"):
        left = r"(?<![\w-])"
        right = r"(?![\w-])"
    if re.fullmatch(r"\d+(?:[.,]\d+)?%?", literal):
        left += r"(?<!\d[.,])"
        if not literal.endswith("%"):
            right += r"(?![.,]\d)"
    return bool(re.search(left + re.escape(literal) + right, text))


def mechanism(literal, output):
    if literal in output:
        return "substring"
    if bounded(literal.casefold(), output.casefold()):
        return "case_only"
    if re.fullmatch(r"\d+[.,]\d+%?", literal):
        other = literal.replace(",", ".") if "," in literal else literal.replace(".", ",")
        if bounded(other, output):
            return "decimal"
    return "other_normalization"


def origin(literal, row):
    if any(bounded(literal, u["text"]) for u in row["active_units"]):
        return "active"
    if any(bounded(literal, text) for text in row["superseded_units"]):
        return "superseded_only"
    return "unresolved"


def permissions(rows):
    counts = Counter(items=0, baseline=0, added_normalized=0, generic_negation=0,
                     generic_without_baseline=0, added_labels=0)
    for row in rows:
        t = row["raw_text"]
        cues = set(extract_invariants(t).prohibition_cues)
        strict = PER_LABELS.intersection(cues)
        normalized = PER_LABELS.intersection(extract_invariants(normalize_for_match(t)).prohibition_cues)
        generic = bool(cues & {"no_clause", "sin_neg"})
        counts.update(items=1, baseline=int(bool(strict)), added_normalized=int(bool(normalized) and not strict),
                      added_labels=int(bool(normalized-strict)), generic_negation=int(generic),
                      generic_without_baseline=int(generic and not strict))
    return dict(counts)


def literal_counts(rows, outputs):
    counts = Counter({k:0 for k in REASONS+STATUS})
    counts.update(items=len(rows), eligible_items=0, flagged_items=0, all_literals=0,
                  eligible=0, excluded=0, accepted=0, flagged=0, original_per=0)
    ratios = []
    for row, output in zip(rows, outputs, strict=True):
        t = row["raw_text"]
        ratio, per = _deterministic_liec_and_per(t, output)
        ratios.append(ratio)
        counts["original_per"] += per
        eligible, flagged = False, False
        for lit in extract_invariants(t).literals:
            counts["all_literals"] += 1
            if not bounded(lit, t):
                counts["excluded"] += 1
                continue
            eligible = True
            counts["eligible"] += 1
            if not literal_present(lit, output):
                continue
            counts["accepted"] += 1
            if bounded(lit, output):
                continue
            flagged = True
            counts["flagged"] += 1
            counts[mechanism(lit, output)] += 1
            counts[origin(lit, row)] += 1
        counts["eligible_items"] += int(eligible)
        counts["flagged_items"] += int(flagged)
    return dict(counts), ratios


def anchor_counts(rows, outputs):
    counts = Counter(items=len(rows), no_anchor=0, dcr_alarms=0, partial_items=0,
                     partial_anchors=0, anchors=0, missing=0, accepted=0)
    for row, output in zip(rows, outputs, strict=True):
        t = row["raw_text"]
        anchors = extract_invariants(t).deictic_anchors
        counts["no_anchor"] += int(not anchors)
        counts["dcr_alarms"] += _deterministic_dcr(t, output)
        norm = normalize_for_match(output)
        partial = False
        for anchor in anchors:
            token = normalize_for_match(anchor)
            counts["anchors"] += 1
            if token not in norm:
                counts["missing"] += 1
                continue
            counts["accepted"] += 1
            if not bounded(token, norm):
                partial = True
                counts["partial_anchors"] += 1
        counts["partial_items"] += int(partial)
    return dict(counts)


def presented_twice(rows, outputs, count):
    if not rows or len(rows) != len(outputs):
        raise ValueError("Emparejamiento incompleto")
    rng = random.Random(42)
    order = list(range(len(rows)))
    rng.shuffle(order)
    swap = [rng.randrange(2) for _ in rows]
    results = []
    for reverse in (0,1):
        outcomes = [None] * len(rows)
        originals = [None] * len(rows)
        for i in order:
            seq = [(0,rows[i]["raw_text"]), (1,outputs[i])]
            if swap[i] ^ reverse:
                seq.reverse()
            for variant, text in seq:
                result = count([rows[i]], [text])
                (outcomes if variant else originals)[i] = result
        results.append((originals, outcomes))
    if results[0] != results[1]:
        raise ValueError("Resultado dependiente del orden de presentación")
    return count(rows, outputs)


def run(bench, gens, ctx, scores):
    rows = bench["primary"]
    study = {"permissions": {}, "primary": {}, "context": {}}
    for key, private in (("public",False), ("private",True)):
        study["permissions"][key] = permissions(
            [x for x in rows if (x["source"] == "private_spoken_corpus") == private])
    for arm in ARMS:
        outputs = gens[arm]["primary"]
        counts, ratios = presented_twice(rows, outputs, literal_counts)
        historical = scores["arms"][arm]
        if (round(sum(ratios)/len(rows),4) != historical["LIEC"]
                or round(counts["original_per"]/len(rows),4) != historical["PER"]):
            raise ValueError("Fallo al reproducir las señales mecánicas")
        study["primary"][arm] = counts
    for variant in VARIANTS:
        outputs = [record["prompts"][variant] for record in ctx]
        counts = presented_twice(bench["blind_ctx"], outputs, anchor_counts)
        if round(counts["dcr_alarms"]/len(outputs),4) != scores["context"][variant]["DCR"]:
            raise ValueError("Fallo al reproducir DCR")
        study["context"][variant] = counts
    if study["primary"]["A0_RAW"]["flagged"] or study["context"]["direct_raw"]["partial_anchors"]:
        raise ValueError("Falló el control de identidad")
    return study


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--pilot", type=Path, default=Path("registry/gate1_pilot_v2.json"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or args.out.resolve().is_relative_to(args.cache_dir.resolve()):
        parser.error("Se requiere una salida nueva fuera de los datos del piloto")
    verify(args.cache_dir)
    def read(name):
        return json.loads((args.cache_dir/name).read_text(encoding="utf-8"))
    report = run(read("gate1_bench_frozen_v2.json"), read("gate1_generations.json"),
                 read("gate1_blind_ctx_v2.json"), json.loads(args.pilot.read_text()))
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print("[DONE] checks", len(report["primary"]), len(report["context"]), flush=True)
