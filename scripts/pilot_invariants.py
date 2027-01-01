"""Reproduce el diagnóstico de EXP-P22 sin exportar ningún literal o texto."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.pilot_denominators import PER_LABELS
from scripts.verify_gate1_cache import ARMS
from src.structurer.invariants import extract_invariants, literal_present, prohibition_label_present


def check_condition(items: list[dict], outputs: list[str], scores: dict) -> dict[str, int]:
    if not items or len(items) != len(outputs):
        raise ValueError("Condición incompleta")
    counts = dict(missing_items=0, missing_literals=0, active=0, only_in_superseded=0, neither=0, per_notes=0)
    kept = []
    for item, text in zip(items, outputs):
        inv = extract_invariants(item["raw_text"])
        missing = [x for x in inv.literals if not literal_present(x, text)]
        kept.append((len(inv.literals) - len(missing)) / len(inv.literals) if inv.literals else 1.0)
        counts["per_notes"] += int(any(not prohibition_label_present(y, text)
                                       for y in PER_LABELS.intersection(inv.prohibition_cues)))
        counts["missing_items"] += int(bool(missing))
        counts["missing_literals"] += len(missing)
        for literal in missing:
            if any(literal_present(literal, u["text"]) for u in item["active_units"]):
                counts["active"] += 1
            elif any(literal_present(literal, u) for u in item["superseded_units"]):
                counts["only_in_superseded"] += 1
            else:
                counts["neither"] += 1
    if round(sum(kept) / len(items), 4) != scores["LIEC"] or round(counts["per_notes"] / len(items), 4) != scores["PER"]:
        raise ValueError("Diferencia con los indicadores originales")
    return counts


def inspect_bank(bench: dict, generations: dict, scores: dict) -> dict:
    clean = bench["clean_ctrl"]
    if [row["raw_text"] for row in clean] != generations["A0_RAW"]["clean_ctrl"]:
        raise ValueError("El control de identidad perdió la alineación")
    checks = [u["text"] in row["raw_text"] for row in clean for u in row["active_units"]]
    if not checks or not all(checks):
        raise ValueError("Hay referencias limpias ausentes de su original")
    return {
        "verbatim_control_units": len(checks),
        "conditions": {arm: check_condition(bench["primary"], generations[arm]["primary"], scores["arms"][arm])
                       for arm in ARMS},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache_dir", type=Path)
    parser.add_argument("scores", type=Path)
    args = parser.parse_args()
    paths = (args.cache_dir / "gate1_bench_frozen_v2.json", args.cache_dir / "gate1_generations.json", args.scores)
    print(json.dumps(inspect_bank(*(json.loads(p.read_text(encoding="utf-8")) for p in paths)), indent=2))
