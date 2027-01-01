"""Diagnóstico de discrepancias del lector de ADR-012. No cambia la decisión de R1."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import time

from src.eval.relations import Reading, restore, stable, summarize
from src.eval.spanish_bank import KINDS, assignment
from src.eval.spanish_calibration import BLOCK, load_bank, load_instrument, reader_block


ROOT = Path(__file__).resolve().parents[2]
LOCKED = {
    "src/eval/spanish_bank.py": "3e61da4284de3a2f7d7e4f122be5dba13890da350567196d737633cd0b38b311",
    "src/eval/relations.py": "d592bec81f15b45af725bccebf24ff710e90f63680a7bcd795faf05f89679fe0",
    "src/eval/spanish_calibration.py": "e0c49c15f1077f0bedd62dc271184d6e96ae0e4c097abebbf7a8217aa43374e9",
    "src/eval/gate1_runner.py": "94216dc15e2891bf6a5e4383b289baff3189eba5c5dfc7e1acef5a9d8567eac9",
    "registry/gate1_es_reader.json": "16d6977a22dd89916e8aa1a4eccb09b09827d9f4ae1006db91849cc3aabc092d",
}
CELLS = ("AP", "BQ", "BP", "AQ")
PAIRS = ("AP_AQ","BP_BQ","AP_BP","AQ_BQ","AP_BQ","BP_AQ")
RULES = "PVUX?"
METRICS = ("n invalid same changed amounts_only rules_only both_changed full_swap "
           "amounts_swapped rules_swapped both_correct only_left only_right both_wrong").split()


def frozen():
    for path, digest in LOCKED.items():
        if hashlib.sha256((ROOT/path).read_bytes()).hexdigest() != digest:
            raise ValueError("Ha cambiado la revisión de calibración")
    return json.loads((ROOT/"registry/gate1_es_reader.json").read_text())


def plan(groups):
    base = list(assignment(groups))
    for label in CELLS:
        jobs = [(i,k,rev ^ (label in ("BP","AQ"))) for rep,i,k,rev in base if rep == int(label[1]=="Q")]
        if len(jobs) != 1800 or len({(i,k) for i,k,_ in jobs}) != 1800:
            raise ValueError("Bloque incompleto")
        yield label, jobs


def comparison(a, b, goal):
    invalid, different = stable(a,b)
    if invalid:
        return Counter(n=1, invalid=1)
    x, y = a.value, b.value
    amounts, rules = x[::2]!=y[::2], x[1::2]!=y[1::2]
    return Counter(
        n=1, same=int(not different), changed=int(different),
        amounts_only=int(amounts and not rules), rules_only=int(rules and not amounts),
        both_changed=int(amounts and rules), full_swap=int(different and x == restore(y, True)),
        amounts_swapped=int(amounts and x[::2] == y[::2][::-1]),
        rules_swapped=int(rules and x[1::2] == y[1::2][::-1]),
        both_correct=int(x == y == goal), only_left=int(x == goal != y),
        only_right=int(y == goal != x), both_wrong=int(x != goal and y != goal),
    )


def first_mention(v):
    pos = [v.text.index(obj) for obj in v.case.scene.objects]
    if pos[0] == pos[1]:
        raise ValueError("Los objetos coinciden")
    return int(pos[1] < pos[0])


def report(groups, data, original, review=None):
    if set(data) != {(lab,i,k) for lab in CELLS for i in range(300) for k in range(6)}:
        raise ValueError("Faltan lecturas o sobran claves")
    initial = {(i,k): rev for rep,i,k,rev in assignment(groups) if rep == 0}
    old = {(r,i,k):data[lab,i,k] for r,lab in enumerate(("AP","BQ")) for i,k in initial}
    replay, code = summarize(groups, old, "reader")
    out = {"full_replay": int(replay == original), "review_checked": int(review is not None),
           "review_matches": int(code == review), "replay_totals": replay["total"]}
    counts = {key: {k:Counter() for k in ("all", *KINDS)} for key in (*PAIRS,"first_P","first_Q")}
    omissions = {key:Counter() for key in CELLS}
    joint = Counter()
    for (i,k), rev in initial.items():
        v = groups[i][k]
        goal = v.state.values()
        obs = {lab:data[lab,i,k] for lab in CELLS}
        def add(key, a, b):
            values = comparison(a,b,goal)
            for kind in (v.kind,"all"):
                counts[key][kind].update(values)
        for pair in PAIRS:
            left, right = pair.split("_")
            add(pair, obs[left], obs[right])
        for layout in ("P","Q"):
            a, b = obs["A"+layout], obs["B"+layout]
            if first_mention(v) != int(rev):
                a, b = b, a
            add("first_"+layout, a, b)
        if v.kind == "omission":
            missing = v.state.rules.index("U")
            def label(x):
                return "?" if x.capped or x.value is None else x.value[2*missing+1]
            for cell,x in obs.items():
                omissions[cell][label(x)] += 1
            joint[label(obs["AP"]) + label(obs["BQ"])] += 1
    out["pairs"] = {key:{k:{m:row[m] for m in METRICS} for k,row in kinds.items()}
                    for key,kinds in counts.items()}
    out["omissions"] = {cell:{r:row[r] for r in RULES} for cell,row in omissions.items()}
    out["omission_table"] = {x+y:joint[x+y] for x in RULES for y in RULES}
    return out


def run(groups, evaluate, progress=True):
    start = time.monotonic()
    data = {}
    for label, jobs in plan(groups):
        for offset in range(0, len(jobs), BLOCK):
            block = jobs[offset:offset+BLOCK]
            messages = [(groups[i][k].case.scene, groups[i][k].text, rev) for i,k,rev in block]
            for (i,k,_), value in zip(block, evaluate(messages), strict=True):
                if not isinstance(value, Reading) or (label,i,k) in data:
                    raise ValueError("Registro inesperado")
                data[label,i,k] = value
            if progress:
                print("[PASS]", label, len(data), "/ 7200 seconds", round(time.monotonic()-start), flush=True)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reference-review", type=Path)
    args = parser.parse_args()
    if args.out.suffix != ".json" or args.out.exists():
        parser.error("Se requiere una salida JSON nueva")
    os.umask(0o077)
    os.environ["HF_HUB_OFFLINE"] = "1"
    original = frozen()
    review = args.reference_review.read_text().strip() if args.reference_review else None
    groups = load_bank()
    from src.eval import gate1_runner as runner
    print("[RUN] reader order", len(groups), flush=True)
    with load_instrument("reader", runner) as (tok, model):
        readings = run(groups, lambda rows: reader_block(runner, tok, model, rows))
    summary = report(groups, readings, original, review)
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(summary, f, sort_keys=True, allow_nan=False)
    print("[DONE] reader order", len(readings), flush=True)
