"""Aplicación de los instrumentos de ADR-012 al banco sintético congelado."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import time

from src.eval.relations import (
    CHECK_BATCH, LIMIT, READER_BATCH, Reading, claims, messages, read_state, restore, summarize,
)
from src.eval.spanish_bank import SEED, assignment, bank, manifest

DESIGN = Path(__file__).resolve().parents[2] / "registry/gate1_es_design.json"
MODEL = "Qwen/Qwen3.5-9B"
BLOCK = 100


def load_bank():
    groups = bank()
    if manifest(groups) != json.loads(DESIGN.read_text(encoding="utf-8")):
        raise ValueError("Ha cambiado el banco de calibración o su asignación")
    return groups


@contextmanager
def load_instrument(name, runner):
    from huggingface_hub import hf_hub_download
    from src.eval.minicheck_tokens import MODEL as CHECK
    from src.eval.stability_runner import Q35_REVISION

    runner.torch.manual_seed(SEED)
    if name == "reader":
        for fname in ("config.json", "tokenizer.json"):
            path = hf_hub_download(MODEL, filename=fname, local_files_only=True)
            if Path(path).parent.name != Q35_REVISION:
                raise ValueError("Revisión inesperada del lector")
        tok, model = runner._load_lm(MODEL)
    elif name == "minicheck":
        tok, model = runner._load_lm(CHECK, trust_remote_code=True)
    else:
        raise ValueError("Instrumento desconocido")
    try:
        if model.dtype != runner.torch.bfloat16:
            raise ValueError("La calibración requiere bf16")
        if name == "minicheck":
            control = runner._score_minicheck_batch(tok, model, [
                ("The train arrived early.", "The train arrived early."),
                ("The train arrived early.", "The train arrived late.")])
            if [x > .5 for x in control] != [True, False]:
                raise ValueError("Fallaron los controles del verificador")
        yield tok, model
    finally:
        del tok, model
        runner._free_vram()


def reader_block(runner, tok, model, requests):
    # El lector recibe solo (escenario, texto, orden). Prefijo fijo en las dos orientaciones.
    prompts = [runner._apply_chat(tok, messages(scene, text, rev)) + "[[" for scene,text,rev in requests]
    if any(len(tok.encode(t, add_special_tokens=False)) > 4096 for t in prompts):
        raise ValueError("Consulta demasiado larga para el lector")
    outputs = runner._generate_batch(tok, model, prompts, max_new_tokens=LIMIT, batch_size=READER_BATCH)
    return [Reading(read_state("[[" + content, rev), count >= LIMIT)
            for (_, _, rev), (content, _, count) in zip(requests, outputs, strict=True)]


def check_block(runner, tok, model, requests):
    pairs = [(text, claim) for scene, text, key, rev in requests for claim in claims(scene, key, rev)]
    if any(len(text) > 3000 or len(claim) > 550 for text, claim in pairs):
        raise ValueError("La pareja se truncaría durante la verificación")
    probs = runner._score_minicheck_batch(tok, model, pairs, batch_size=CHECK_BATCH)
    if len(probs) != len(pairs) or any(not math.isfinite(p) or not 0 <= p <= 1 for p in probs):
        raise ValueError("Probabilidades inválidas o incompletas")
    readings = []
    for j, (_, _, _, rev) in enumerate(requests):
        # 1 indica que el documento no supera el umbral estricto del verificador.
        values = [int(p <= .5) for p in probs[4*j:4*(j+1)]]
        readings.append(Reading(restore(values, rev)))
    return readings


def run(groups, instrument, evaluate, *, progress=True):
    jobs = list(assignment(groups))
    if len(jobs) != 3600 or len(jobs) % BLOCK or BLOCK % READER_BATCH:
        raise ValueError("Tamaño no compatible con el orden fijado")
    done = {}
    start = time.monotonic()
    for offset in range(0, len(jobs), BLOCK):
        block = jobs[offset:offset+BLOCK]
        requests = []
        for _, i, k, rev in block:
            v = groups[i][k]
            if instrument == "reader":
                requests.append((v.case.scene, v.text, rev))
            elif instrument == "minicheck":
                requests.append((v.case.scene, v.text, v.case.key, rev))
            else:
                raise ValueError("Instrumento no registrado")
        results = evaluate(requests)
        for (rep, i, k, _), value in zip(block, results, strict=True):
            if (rep,i,k) in done or not isinstance(value, Reading):
                raise ValueError("Presentación duplicada o mal formada")
            done[rep,i,k] = value
        if progress:
            print("[PASS]", instrument, len(done), "/", len(jobs),
                  "seconds", round(time.monotonic()-start), flush=True)
    return summarize(groups, done, instrument)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instrument", choices=("reader", "minicheck"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    review = args.out.with_suffix(".review")
    if args.out.suffix != ".json" or args.out.exists() or review.exists():
        parser.error("Se requiere una ruta JSON nueva")
    os.umask(0o077)
    os.environ["HF_HUB_OFFLINE"] = "1"
    groups = load_bank()
    from src.eval import gate1_runner as runner
    print("[RUN]", args.instrument, len(groups), "situations", flush=True)
    evaluate = reader_block if args.instrument == "reader" else check_block
    with load_instrument(args.instrument, runner) as (tok, model):
        report, decisions = run(groups, args.instrument, lambda rows: evaluate(runner, tok, model, rows))
    # Código separado, nunca en el informe público. Se usa solo para la concordancia humana.
    with review.open("x", encoding="utf-8") as f:
        f.write(decisions + "\n")
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(report, f, sort_keys=True, allow_nan=False)
    print("[DONE]", args.instrument, report["total"]["n"], flush=True)


if __name__ == "__main__":
    main()
