"""Repeticiones H1.3 y perturbación de puntuación de ADR-005.

Uso en el nodo autorizado con la caché íntegra de v2 y los pesos locales.
Solo el JSON final, con hojas numéricas, se destina a la exportación.
El estado temporal con firmas por entrada permanece en ese nodo.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import asdict
import json
import os
from pathlib import Path
import socket
import subprocess
import time
import urllib.request

from pydantic import ValidationError

from scripts.verify_gate1_cache import verify
from src.eval.stability import (
    R, SEED, Observation, binary_comparison, observation, repeat_details, signature,
    stress_details, stress_plan, sum_stress, summarize_repeats,
)
from src.structurer import (
    SemanticIR, build_a2_free_prompt, compile_ir, flat_ir_json_schema, segment_into_clauses,
    should_passthrough, verify_and_repair_ir,
)
from src.structurer.segmenter import format_clauses_for_prompt


Q4_REVISION = "e1bd2361e113c6445bcacb4f1f9c8b99e46a2dda"
Q35_REVISION = "c202236235762e1c871ad0ccb60c8ee5ba337b9a"
MAX_OUTPUT = 900
ARMS = ("A3", "A2_free")


@contextmanager
def local_q4(runner, llama_dir: Path):
    """Solo acepta las piezas locales fijadas y solo sirve en la interfaz de bucle."""
    from huggingface_hub import hf_hub_download

    binary, ld_path = runner._find_llama_server_and_ld_path(llama_dir)
    if not binary:
        raise FileNotFoundError("Se necesita el ejecutable del piloto")
    shards = [hf_hub_download(runner.QWEN4_GGUF_REPO, filename=k, revision=Q4_REVISION,
                              local_files_only=True) for k in runner.QWEN4_GGUF_SHARDS]
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    endpoint = f"http://127.0.0.1:{port}"
    args = [str(binary), "-m", shards[0], "--host", "127.0.0.1", "--port", str(port),
            "-ngl", "999", "-c", "16384", "-np", "4", "--reasoning-budget", "0"]
    proc = subprocess.Popen(args, env=dict(os.environ, LD_LIBRARY_PATH=ld_path),
                            stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        until = time.monotonic() + 210
        while time.monotonic() < until:
            if proc.poll() is not None:
                raise RuntimeError(f"El servidor local terminó con estado {proc.returncode}")
            try:
                with opener.open(endpoint + "/health", timeout=3) as response:
                    if response.status == 200:
                        break
            except OSError:
                pass
            time.sleep(2)
        else:
            raise TimeoutError("El motor local no se inició a tiempo")
        schema = flat_ir_json_schema()

        def generate(batch, structured, *, workers=4):
            if workers not in (1, 4):
                raise ValueError("Concurrencia fuera del plan")
            def infer(messages):
                if proc.poll() is not None:
                    raise RuntimeError("Servidor detenido antes de generar")
                spec = {
                    "messages": messages, "temperature": 0.0, "seed": SEED, "max_tokens": MAX_OUTPUT,
                    "chat_template_kwargs": {"enable_thinking": False}, "cache_prompt": False,
                }
                if structured:
                    spec["response_format"] = {
                        "type": "json_schema",
                        "json_schema": {"name": "SemanticIR", "strict": True, "schema": schema},
                    }
                request = urllib.request.Request(endpoint + "/v1/chat/completions",
                    data=json.dumps(spec).encode(), headers={"Content-Type": "application/json"})
                with opener.open(request, timeout=240) as response:
                    choice = json.loads(response.read())["choices"][0]
                return choice["message"].get("content") or "", choice["finish_reason"] == "length"

            with ThreadPoolExecutor(max_workers=workers) as executor:
                yield from executor.map(infer, batch)

        yield generate
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


@contextmanager
def local_9b(runner):
    from huggingface_hub import hf_hub_download

    model_name = "Qwen/Qwen3.5-9B"
    # La resolución de main que emplea el piloto debe coincidir con la revisión fijada.
    for name in ("config.json", "tokenizer.json"):
        path = hf_hub_download(model_name, filename=name, local_files_only=True)
        if Path(path).parent.name != Q35_REVISION:
            raise ValueError("Revisión local de 9B distinta de la fijada")
    runner.torch.manual_seed(SEED)
    tok, model = runner._load_lm(model_name)

    def generate(batch, structured):
        runner.torch.manual_seed(SEED)
        prefix = runner.A3_JSON_PREFILL if structured else ""
        prompts = [runner._apply_chat(tok, messages) + prefix for messages in batch]
        if any(len(tok.encode(t, add_special_tokens=False)) > 4096 for t in prompts):
            raise ValueError("La entrada excede el presupuesto del piloto")
        for text, _, count in runner._generate_batch(
                tok, model, prompts, max_new_tokens=MAX_OUTPUT, batch_size=10):
            # El último token puede ser EOS. Se marca conservadoramente el tope alcanzado.
            yield prefix + text, count >= MAX_OUTPUT

    try:
        yield generate
    finally:
        del model, tok
        runner._free_vram()


def structured_observation(text, clauses, parsed, *, called=True, truncated=False):
    ir = None
    if parsed is not None:
        try:
            ir = SemanticIR.model_validate(parsed)
        except ValidationError:
            pass
    fixed, report = verify_and_repair_ir(text, clauses, ir, preserve_deictics=True)
    final = compile_ir(fixed, "F2_TYPED_MARKDOWN", report=report, raw_text=text)
    return observation(text, final, raw_ir=ir, ir=fixed, report=report, called=called,
                       truncated=truncated)


def generate_stage(texts, arm, generate, runner):
    structured = arm == "A3"
    results = [None] * len(texts)
    queued = []
    prompts = []
    for i, text in enumerate(texts):
        clauses = segment_into_clauses(text) if structured else []
        if structured and should_passthrough(text, clauses, None):
            results[i] = structured_observation(text, clauses, None, called=False)
            continue
        if structured:
            messages = [
                {"role": "system", "content": runner.A3_SYSTEM_PROMPT},
                {"role": "user", "content": f"Clausulas del dictado:\n{format_clauses_for_prompt(clauses)}"},
            ]
        else:
            messages = build_a2_free_prompt(text)
        queued.append((i, text, clauses))
        prompts.append(messages)
    answers = generate(prompts, structured)
    for k, ((i, text, clauses), (answer, limit)) in enumerate(zip(queued, answers, strict=True), 1):
        if structured:
            results[i] = structured_observation(text, clauses, runner._extract_json_obj(answer),
                                                truncated=limit)
        else:
            results[i] = observation(text, runner._strip_think(answer), truncated=limit)
        if k % 50 == 0:
            print("[PASS]", arm, k, len(queued), flush=True)
    if any(v is None for v in results):
        raise ValueError("Lote desalineado")
    return results


def groups(items: list[dict], baseline: list[Observation]) -> dict[str, list[int]]:
    indices = list(range(len(items)))
    return {
        "all": indices,
        "public": [i for i in indices if items[i]["source"] != "private_spoken_corpus"],
        "private": [i for i in indices if items[i]["source"] == "private_spoken_corpus"],
        "long_80": [i for i in indices if len(items[i]["raw_text"].split()) >= 80],
        "prior_30": [i for i in indices if len(items[i]["raw_text"].split()) >= 25][:30],
        "a3_called": [i for i in indices if baseline[i].called],
        "a3_bypass": [i for i in indices if not baseline[i].called],
    }


def stages(texts):
    targets, passes = stress_plan(texts)
    if not targets:
        raise ValueError("No hay entradas con puntuación elegible")
    for arm in ARMS:
        yield arm + "_r0", arm, texts
    for p, seq in enumerate(passes):
        for arm in ARMS:
            yield arm + f"_s{p}", arm, [text for _, _, text in seq]
    for r in range(1, R):
        for arm in ARMS:
            yield arm + f"_r{r}", arm, texts


def summary(items, completed, *, arms=ARMS, structured=("A3",)):
    total = 2 * (R+2)
    result = {"complete": 0, "stages": len(completed), "planned": total, "n": len(items),
              "r": R, "seed": SEED, "max_tokens": MAX_OUTPUT}
    if not completed:
        return result
    texts = [row["raw_text"] for row in items]
    baseline = next(completed[k+"_r0"] for k in structured if k+"_r0" in completed)
    subsets = groups(items, baseline)
    details = {}
    for arm in arms:
        runs = [completed[arm+f"_r{i}"] for i in range(R) if arm+f"_r{i}" in completed]
        if not runs:
            continue
        out = result[arm] = {"runs": len(runs)}
        out["n_still_identical"] = sum(len({x.exact for x in entries}) == 1 for entries in zip(*runs))
        if arm+"_s1" in completed:
            paired = stress_details(texts, runs[0], [completed[arm+f"_s{i}"] for i in range(2)])
            indices = dict(subsets)
            for name, flag in (("same_boundaries", 0), ("different_boundaries", 1)):
                indices[name] = [i for i, row in paired.items() if row["segmentation_changed"] == flag]
            out["stress"] = {name: sum_stress(paired, ids) for name, ids in indices.items()}
        if len(runs) == R:
            details[arm] = repeat_details(runs, arm in structured)
            out["repeats"] = {name: summarize_repeats(details[arm], ids, with_intervals=name == "all")
                              for name, ids in subsets.items()}
    if len(completed) == total:
        result["paired_eos"] = {name: binary_comparison(*[
            [details[arm][i]["eos"] for i in subsets[name]] for arm in arms
        ]) for name in ("all", "a3_called") if subsets[name]}
        result["complete"] = 1
    return result


def atomic(path, content):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(content, sort_keys=True, allow_nan=False), encoding="utf-8")
    tmp.replace(path)


def resume(path, key, plan):
    if not path.exists():
        return {}
    stored = json.loads(path.read_text(encoding="utf-8"))
    done = stored["completed"]
    if stored["key"] != key or set(done) != set(k for k, _, _ in plan[:len(done)]):
        raise ValueError("El estado parcial pertenece a otra corrida o está desalineado")
    completed = {}
    for stage, _, texts in plan[:len(done)]:
        if len(done[stage]) != len(texts):
            raise ValueError("Etapa incompleta")
        completed[stage] = []
        for row in done[stage]:
            for field in ("before", "after"):
                if row[field] is not None:
                    row[field] = tuple(tuple(a) for a in row[field])
            completed[stage].append(Observation(**row))
    return completed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("q4", "9b"), required=True)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--llama-dir", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    os.environ["HF_HUB_OFFLINE"] = "1"
    if args.out.suffix != ".json" or args.out.resolve().is_relative_to(args.cache_dir.resolve()):
        parser.error("Se requiere una salida JSON fuera del banco original")
    if args.out.exists() and not args.out.with_suffix(".state").exists():
        parser.error("La salida existente carece de estado para continuar")
    verify(args.cache_dir)
    items = json.loads((args.cache_dir / "gate1_bench_frozen_v2.json").read_text())["primary"]
    texts = [row["raw_text"] for row in items]
    plan = list(stages(texts))
    src_dir = Path(__file__).resolve().parents[1]
    code = [p.read_text(encoding="utf8") for p in sorted(src_dir.rglob("*.py"))
            if p.name != "recover_context.py"]
    key = signature(json.dumps([args.engine, code, items, plan], sort_keys=True))
    private = args.out.with_suffix(".state")
    completed = resume(private, key, plan)
    if len(completed) == len(plan):
        atomic(args.out, summary(items, completed))
        print("[DONE] already complete", flush=True)
        return
    from src.eval import gate1_runner as runner
    start = time.monotonic()
    llama_dir = args.llama_dir or args.cache_dir.parent / "llama_cpp"
    backend = local_q4(runner, llama_dir) if args.engine == "q4" else local_9b(runner)
    print("[RUN]", args.engine, "n", len(items), "eligible", len(stress_plan(texts)[0]),
          "resume", len(completed), flush=True)
    with backend as generate:
        for stage, arm, data in plan[len(completed):]:
            print("[STAGE]", stage, "n", len(data), flush=True)
            completed[stage] = generate_stage(data, arm, generate, runner)
            atomic(private, {"key": key, "completed": {
                k: [asdict(obs) for obs in run] for k, run in completed.items()}})
            report = summary(items, completed)
            atomic(args.out, report)
            print("[REPEAT]", stage, report["stages"], "/", len(plan), "same",
                  report[arm]["n_still_identical"], "seconds", round(time.monotonic()-start), flush=True)
    print("[DONE]", args.engine, len(completed), flush=True)


if __name__ == "__main__":
    main()
