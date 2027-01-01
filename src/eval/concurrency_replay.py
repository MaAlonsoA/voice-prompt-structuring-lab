"""Cruce H1.3 con servidor único y una o hasta cuatro solicitudes simultáneas (ADR-008)."""
from __future__ import annotations

import argparse
from functools import partial
import json
import os
from pathlib import Path
import random
import time

from scripts.verify_gate1_cache import verify
from src.eval.stability import R, SEED, stress_plan
from src.eval.stability_runner import atomic, generate_stage, local_q4, summary
from src.structurer import segment_into_clauses, should_passthrough

CONDITIONS = ("one", "four")
WORKERS = {"one": 1, "four": 4}


def plan(texts):
    rng = random.Random(SEED)
    orders = [CONDITIONS, CONDITIONS[::-1]] * (R // 2)
    if len(orders) != R:
        raise ValueError("Se necesita un número par de rondas")
    rng.shuffle(orders)
    targets, stress = stress_plan(texts)
    if not targets:
        raise ValueError("No hay estímulos de puntuación")
    for run, pair in enumerate(orders):
        for condition in pair:
            yield condition + f"_r{run}", condition, texts
        if run == 0:
            orientation = rng.randrange(2)
            for i, block in enumerate(stress):
                inputs = [t for _, _, t in block]
                for condition in (CONDITIONS[::-1] if orientation ^ i else CONDITIONS):
                    yield condition + f"_s{i}", condition, inputs


def report(items, completed):
    expected = list(plan([i["raw_text"] for i in items]))
    if list(completed) != [k for k, _, _ in expected[:len(completed)]]:
        raise ValueError("Las etapas no coinciden con el orden fijado")
    for key, _, texts in expected[:len(completed)]:
        if len(completed[key]) != len(texts):
            raise ValueError("Bloque incompleto")
        pair = [f"{c}_{key.split('_')[1]}" for c in CONDITIONS]
        if all(k in completed for k in pair):
            one, four = [completed[k] for k in pair]
            if any(x.called != y.called for x,y in zip(one, four)):
                raise ValueError("Cambió la ruta inicial entre condiciones")
    out = summary(items, completed, arms=CONDITIONS, structured=CONDITIONS)
    out["one_first"] = sum(name.startswith("one_r") for name, _, _ in expected[::2])
    out["four_first"] = sum(name.startswith("four_r") for name, _, _ in expected[::2])
    if out["complete"]:
        if out["one"]["repeats"]["all"]["attempted"] != out["four"]["repeats"]["all"]["attempted"]:
            raise ValueError("Distinto número de llamadas")
    return out


def run(items, generate, runner, dest):
    start = time.monotonic()
    texts = [i["raw_text"] for i in items]
    completed = {}
    for key, condition, inputs in plan(texts):
        print("[STAGE]", key, len(inputs), flush=True)
        completed[key] = generate_stage(inputs, "A3", partial(generate, workers=WORKERS[condition]), runner)
        out = report(items, completed)
        atomic(dest, out)
        print("[REPEAT]", key, out["stages"], "/", out["planned"],
              "same", out[condition]["n_still_identical"], "seconds", round(time.monotonic()-start), flush=True)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--llama-dir", type=Path)
    args = parser.parse_args()
    if args.out.suffix != ".json" or args.out.exists() or args.out.resolve().is_relative_to(args.cache_dir.resolve()):
        parser.error("Se requiere una salida JSON nueva fuera del banco")
    os.umask(0o077)
    os.environ["HF_HUB_OFFLINE"] = "1"
    verify(args.cache_dir)
    bench = json.loads((args.cache_dir / "gate1_bench_frozen_v2.json").read_text())["primary"]
    originals = [row["raw_text"] for row in bench]
    n_calls = sum(not should_passthrough(t, segment_into_clauses(t), None) for t in originals)
    if n_calls != 98 or len(stress_plan(originals)[0]) != 96:
        raise ValueError("El banco no coincide con los denominadores previstos")
    llama_dir = args.llama_dir or args.cache_dir.parent / "llama_cpp"
    from src.eval import gate1_runner
    print("[RUN] concurrency", len(bench), "eligible", len(stress_plan(originals)[0]), flush=True)
    with local_q4(gate1_runner, llama_dir) as backend:
        results = run(bench, backend, gate1_runner, args.out)
    if not results["complete"] or results["paired_eos"]["a3_called"]["n"] != 98:
        raise ValueError("Cruce incompleto")
    print("[DONE] concurrency", results["stages"], flush=True)
