"""Runner completo de Puerta 1 en GPU cloud 40 GB (bf16 puro + Qwen4-35B-A3B 4-bit + Bespoke-MiniCheck-7B).

Diseno aseptico:
- Lee corpus privado desde --private-dir (nunca hardcodea rutas ni exporta textos privados).
- Guarda UNICAMENTE metricas numericas agregadas (IC 95% BCa, p-valores McNemar/Holm) en --output-json.
- Soporta ejecucion por etapas con cache en disco (/content/gate1_cache/) para resiliencia.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import gc
import json
import math
import os
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tarfile
import time
from typing import Any
import urllib.error
import urllib.request

import torch
from datasets import load_dataset
from huggingface_hub import hf_hub_download
from pydantic import ValidationError
from transformers import AutoModelForCausalLM, AutoTokenizer

try:
    from transformers import AutoModelForImageTextToText
except ImportError:  # pragma: no cover
    AutoModelForImageTextToText = None

try:
    from transformers import FineGrainedFP8Config
except ImportError:  # pragma: no cover
    FineGrainedFP8Config = None

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.structurer import (
    SemanticIR,
    build_a2_free_prompt,
    build_muesli_v15_prompt,
    compile_ir,
    extract_invariants,
    flat_ir_json_schema,
    run_a0_raw,
    run_a1_lexical_only,
    segment_into_clauses,
    should_passthrough,
    verify_and_repair_ir,
)
from src.structurer.invariants import literal_present, normalize_for_match, prohibition_label_present
from src.structurer.segmenter import format_clauses_for_prompt
from src.eval.metrics import bootstrap_ci, exact_mcnemar_pvalue, holm_bonferroni, slot_agreement_f1

SEED = 20270101
LLAMA_CPP_TAG = "b13879"
QWEN4_GGUF_REPO = "unsloth/Qwen4-35B-A3B-GGUF"
QWEN4_GGUF_SHARDS = [
    "UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf",
    "UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf",
]
GOLD_ADJUDICATOR_MODEL = "mistralai/Ministral-3-8B-Instruct-2512"

MINICHECK_SYS = (
    "Determine whether the provided claim is consistent with the corresponding document. "
    "Consistency in this context implies that all information presented in the claim is "
    "substantiated by the document. If not, it should be considered inconsistent. Please "
    "assess the claim's consistency with the document by responding with either \"Yes\" or \"No\"."
)

A3_JSON_PREFILL = '{"speech_act": "'

A3_SYSTEM_PROMPT = (
    "Eres un extractor semantico ultra-fiel de prompts dictados por voz.\n"
    "Recibes clausulas numeradas [S1], [S2], ... y devuelves UNICAMENTE un objeto JSON valido.\n\n"
    "Campos del JSON:\n"
    '- "speech_act": "TASK_EXECUTION" | "ANALYTICAL_IDEATION" | "FOLLOWUP_EDIT" | "MIXED"\n'
    '- "units": lista no vacia de objetos con:\n'
    '  - "source_ids": lista de ENTEROS puros (ej. [1], [2, 3]; NUNCA strings como "S1")\n'
    '  - "status": "ACTIVE" | "SUPERSEDED" | "FILLER"\n'
    '  - "superseded_by": entero de clausula que rectifica esta unidad o null\n'
    '  - "slot": "GOAL" | "SUBTASK" | "IDEA" | "HYPOTHESIS" | "ARGUMENT_EVIDENCE" | '
    '"CONTEXT" | "HARD_CONSTRAINT" | "PROHIBITION_PERMISSION" | "OPEN_QUESTION"\n'
    '  - "rel_target": entero de clausula relacionada o null\n'
    '  - "order_key": entero ascendente de orden logico final (1, 2, 3...)\n'
    '  - "clean_text": texto fiel y limpio en el idioma original del dictado\n\n'
    "Ejemplo exacto de salida para '[S1] haz el resumen en 2 frases [S2] no espera mejor en 5 puntos sin borrar rutas':\n"
    '{"speech_act": "TASK_EXECUTION", "units": ['
    '{"source_ids": [1], "status": "SUPERSEDED", "superseded_by": 2, "slot": "GOAL", "rel_target": null, "order_key": 1, "clean_text": "Haz el resumen en 2 frases"}, '
    '{"source_ids": [2], "status": "ACTIVE", "superseded_by": null, "slot": "GOAL", "rel_target": null, "order_key": 2, "clean_text": "Haz el resumen en 5 puntos sin borrar rutas"}'
    "]}\n\n"
    "Reglas estrictas:\n"
    "1. Toda clausula [S1..Sn] debe aparecer en source_ids de alguna unidad.\n"
    "2. Usa SUPERSEDED solo si el hablante rectifica o descarta explicitamente una idea previa.\n"
    "3. Usa FILLER solo para muletillas vacias sin contenido, rutas ni numeros.\n"
    "4. Conserva literales tecnicos, rutas, flags, numeros, negaciones y permisos exactos.\n"
    "5. NO inventes referentes para pronombres/deicticos ('eso', 'el otro', 'como antes'); conservalos literales.\n"
    "6. No escribas texto ni bloques markdown fuera del JSON."
)

GOLD_ADJ_SYSTEM_PROMPT = (
    "Eres un anotador cientifico independiente de dictados hablados.\n"
    "Separa las afirmaciones vigentes del usuario ('active_statements') de las ordenes "
    "explicitamente descartadas/rectificadas por el propio hablante ('retracted_statements').\n"
    "Devuelve UNICAMENTE JSON valido con la forma:\n"
    '{"active_statements": ["..."], "retracted_statements": ["..."]}\n'
    "Reglas:\n"
    "1. Excluye muletillas vacias ('eh', 'um', 'no espera', 'o sea') y repeticiones.\n"
    "2. Conserva TODA restriccion, ruta, flag, numero, negacion o permiso vigente en active_statements.\n"
    "3. Solo pon algo en retracted_statements cuando el hablante lo cancele o sustituya explicitamente."
)

GOLD_REWRITE_SYSTEM_PROMPT = (
    "Reescribe el ultimo turno del usuario en una sola instruccion autonoma y fiel en el mismo idioma, "
    "resolviendo unicamente los pronombres o referencias implicitas ('eso', 'ese archivo', 'him', 'it') "
    "usando el historial breve proporcionado. No respondas la pregunta ni inventes datos nuevos. "
    "Devuelve solo la pregunta/instruccion reescrita."
)


def _free_vram() -> None:
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        torch.cuda.ipc_collect()


def _verify_minicheck_rope(model) -> None:
    """Restaura con el constructor original las frecuencias no persistentes de InternLM2."""
    layers = model.model.layers
    if len(layers) != model.config.num_hidden_layers or not layers:
        raise ValueError("Número de capas del verificador incorrecto")
    restored = 0
    for layer in layers:
        attn = layer.attention
        if attn.rope_theta != 1_000_000 or attn.head_dim != 128:
            raise ValueError("Configuración posicional inesperada en el verificador")
        ref = torch.tensor([attn.rope_theta ** (-i / attn.head_dim)
                            for i in range(0, attn.head_dim, 2)], dtype=torch.float32)
        freq = attn.rotary_emb.inv_freq
        if freq.is_meta or not torch.allclose(freq.detach().cpu().float(), ref, atol=0.0):
            attn._init_rope()
            attn.rotary_emb.to(device=attn.wqkv.weight.device)
            restored += 1
        actual = attn.rotary_emb.inv_freq.detach().cpu().float()
        if not torch.allclose(actual, ref, atol=0.0):
            raise ValueError("Frecuencias posicionales no válidas tras la carga")
    print(f"[EVAL] RoPE verificado en {len(layers)} capas. Restauradas: {restored}.", flush=True)


def _load_lm(model_id: str, trust_remote_code: bool = False):
    print(f"[LOAD] {model_id} (bfloat16)...", flush=True)
    from src.eval.minicheck_tokens import MODEL, REVISION

    version = {"revision": REVISION} if model_id == MODEL else {}
    tok = AutoTokenizer.from_pretrained(model_id, trust_remote_code=trust_remote_code, **version)
    if tok.pad_token_id is None and tok.eos_token_id is not None:
        tok.pad_token_id = tok.eos_token_id

    attempts: list[tuple[str, Any, dict[str, Any]]] = [
        ("AutoModelForCausalLM/dtype", AutoModelForCausalLM, {"dtype": torch.bfloat16, "device_map": "cuda:0", "trust_remote_code": trust_remote_code}),
        ("AutoModelForCausalLM/torch_dtype", AutoModelForCausalLM, {"torch_dtype": torch.bfloat16, "device_map": "cuda:0", "trust_remote_code": trust_remote_code}),
    ]
    if AutoModelForImageTextToText is not None:
        attempts.append(
            ("AutoModelForImageTextToText/dtype", AutoModelForImageTextToText, {"dtype": torch.bfloat16, "device_map": "cuda:0", "trust_remote_code": trust_remote_code})
        )
        if FineGrainedFP8Config is not None:
            attempts.append(
                (
                    "AutoModelForImageTextToText/fp8_dequant",
                    AutoModelForImageTextToText,
                    {
                        "dtype": torch.bfloat16,
                        "device_map": "cuda:0",
                        "trust_remote_code": trust_remote_code,
                        "quantization_config": FineGrainedFP8Config(dequantize=True),
                    },
                )
            )
    if FineGrainedFP8Config is not None:
        attempts.append(
            (
                "AutoModelForCausalLM/fp8_dequant",
                AutoModelForCausalLM,
                {
                    "dtype": torch.bfloat16,
                    "device_map": "cuda:0",
                    "trust_remote_code": trust_remote_code,
                    "quantization_config": FineGrainedFP8Config(dequantize=True),
                },
            )
        )

    last_err: Exception | None = None
    for label, cls, kwargs in attempts:
        try:
            model = cls.from_pretrained(model_id, **kwargs, **version)
            if model_id == MODEL:
                _verify_minicheck_rope(model)
            model.eval()
            print(f"  [LOADED] {model_id} via {label}", flush=True)
            return tok, model
        except Exception as e:
            if model_id == MODEL:
                raise
            last_err = e
            print(f"  [LOAD_RETRY] {model_id} via {label} failed: {type(e).__name__}: {str(e)[:220]}", flush=True)
    raise RuntimeError(f"No se pudo cargar {model_id}: {last_err}")


def _strip_think(text: str) -> str:
    if "</think>" in text:
        text = text.split("</think>", 1)[1]
    return text.strip()


def _extract_json_obj(text: str) -> dict[str, Any] | list[Any] | None:
    cleaned = _strip_think(text)
    m_fence = re.search(r"```(?:json)?\s*([\[{].*[\]}])\s*```", cleaned, re.S)
    if m_fence:
        cleaned = m_fence.group(1)
    start_obj = cleaned.find("{")
    end_obj = cleaned.rfind("}")
    if start_obj != -1 and end_obj != -1 and end_obj > start_obj:
        blob = cleaned[start_obj : end_obj + 1]
        try:
            return json.loads(blob)
        except json.JSONDecodeError:
            pass
    start_arr = cleaned.find("[")
    end_arr = cleaned.rfind("]")
    if start_arr != -1 and end_arr != -1 and end_arr > start_arr:
        try:
            return json.loads(cleaned[start_arr : end_arr + 1])
        except json.JSONDecodeError:
            pass
    return None


def _get_eos_ids(tok) -> list[int]:
    ids: list[int] = []
    if tok.eos_token_id is not None:
        if isinstance(tok.eos_token_id, list):
            ids.extend(int(i) for i in tok.eos_token_id)
        else:
            ids.append(int(tok.eos_token_id))
    for special in ("<|im_end|>", "<|endoftext|>", "<end_of_turn>", "</s>", "[/INST]"):
        tid = tok.convert_tokens_to_ids(special)
        if isinstance(tid, int) and tid >= 0 and tid != tok.unk_token_id and tid not in ids:
            ids.append(tid)
    return ids or [0]


def _generate_batch(
    tok,
    model,
    prompts: list[str],
    *,
    max_new_tokens: int = 512,
    batch_size: int = 8,
    stop_strings: list[str] | None = None,
) -> list[tuple[str, int, int]]:
    if not prompts:
        return []
    tok.padding_side = "left"
    if tok.pad_token_id is None:
        tok.pad_token_id = tok.eos_token_id
    eos_ids = _get_eos_ids(tok)
    results: list[tuple[str, int, int]] = []
    for start in range(0, len(prompts), batch_size):
        chunk = prompts[start : start + batch_size]
        inputs = tok(
            chunk,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=4096,
            add_special_tokens=False,
        ).to("cuda:0")
        padded_in_len = int(inputs["input_ids"].shape[-1])
        attn_lens = inputs["attention_mask"].sum(dim=-1).tolist()
        with torch.no_grad():
            out = model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                temperature=None,
                top_p=None,
                top_k=None,
                eos_token_id=eos_ids,
                pad_token_id=tok.pad_token_id,
            )
        for row_idx in range(len(chunk)):
            gen_ids = out[row_idx, padded_in_len:]
            decoded = tok.decode(gen_ids, skip_special_tokens=False)
            if stop_strings:
                for ss in stop_strings:
                    if ss in decoded:
                        decoded = decoded.split(ss, 1)[0]
            for marker in ("<|im_end|>", "<|endoftext|>", "<end_of_turn>", "</s>"):
                if marker in decoded:
                    decoded = decoded.split(marker, 1)[0]
            gen_list = gen_ids.tolist()
            eff_out = len(gen_list)
            for k, tid in enumerate(gen_list):
                if tid in eos_ids:
                    eff_out = k + 1
                    break
            results.append((decoded.strip(), int(attn_lens[row_idx]), eff_out))
    return results


def _apply_chat(tok, messages: list[dict[str, str]]) -> str:
    try:
        return tok.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
        )
    except TypeError:
        return tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)


def _split_claims(text: str) -> list[str]:
    """Divide la salida del estructurador en afirmaciones atomicas ignorando cabeceras de plantilla."""
    lines = []
    for raw_ln in text.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        if re.fullmatch(r"##\s+.+|</?prompt[^>]*>", ln):
            continue
        ln = re.sub(r"^[-*]\s+|^\[[A-Z0-9\->]+\]\s*", "", ln)
        ln = re.sub(r"</?[a-z_]+(?:\s+[^>]*)?>", "", ln).strip()
        if len(ln.split()) >= 3:
            lines.append(ln)
    sents: list[str] = []
    for ln in lines:
        for part in re.split(r"(?<=[.!?])\s+", ln):
            p = part.strip()
            if len(p.split()) >= 3:
                sents.append(p)
    return sents


def _first_two_sentences(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", cleaned) if p.strip()]
    if not parts:
        return cleaned[:400]
    return " ".join(parts[:2])[:500]


def _clause_covered_by_statements(clause_text: str, statements: list[str]) -> bool:
    c_norm = normalize_for_match(clause_text)
    if not c_norm:
        return True
    joined_norm = " | ".join(normalize_for_match(s) for s in statements if s)
    if c_norm in joined_norm:
        return True
    inv = extract_invariants(clause_text)
    if inv.literals and all(literal_present(lit, joined_norm) for lit in inv.literals):
        c_toks = {t for t in re.findall(r"[a-z0-9]{3,}", c_norm)}
        j_toks = {t for t in re.findall(r"[a-z0-9]{3,}", joined_norm)}
        if not c_toks or (len(c_toks & j_toks) / len(c_toks)) >= 0.55:
            return True
    c_toks = {t for t in re.findall(r"[a-z0-9]{3,}", c_norm)}
    if len(c_toks) >= 2:
        for s in statements:
            s_toks = {t for t in re.findall(r"[a-z0-9]{3,}", normalize_for_match(s))}
            if s_toks and (len(c_toks & s_toks) / len(c_toks)) >= 0.72:
                return True
    return False


def _adjudicate_private_gold(
    priv_rows: list[dict[str, Any]],
    rec_rows: list[dict[str, Any]],
    canard_rows: list[dict[str, Any]],
    cache_dir: pathlib.Path,
) -> dict[str, Any]:
    """Adjudica gold independiente para PRIV_001..PRIV_060 y gold_rewrite para blind_ctx usando familia Mistral."""
    adj_path = cache_dir / "private_gold_adjudication.json"
    if adj_path.exists():
        data = json.loads(adj_path.read_text(encoding="utf-8"))
        if len(data.get("private_items", {})) == len(priv_rows) and len(data.get("ctx_rewrites", {})) >= len(rec_rows) + len(canard_rows):
            print(f"[GOLD] Loaded cached independent adjudication ({len(data['private_items'])} priv, {len(data['ctx_rewrites'])} ctx)", flush=True)
            return data

    print(f"[GOLD] Running independent adjudication with {GOLD_ADJUDICATOR_MODEL}...", flush=True)
    tok, model = _load_lm(GOLD_ADJUDICATOR_MODEL)
    private_items: dict[str, Any] = {}
    ctx_rewrites: dict[str, str] = {}

    try:
        # 1. Adjudicar PRIV_001..PRIV_060
        adj_prefill = '{"active_statements": ['
        prompts_priv = [
            _apply_chat(
                tok,
                [
                    {"role": "system", "content": GOLD_ADJ_SYSTEM_PROMPT},
                    {"role": "user", "content": f"Dictado original:\n{str(r['raw_text']).strip()}"},
                ],
            )
            + adj_prefill
            for r in priv_rows
        ]
        outs_priv = _generate_batch(tok, model, prompts_priv, max_new_tokens=640, batch_size=8)
        for row, (dec, _, _) in zip(priv_rows, outs_priv):
            raw = str(row["raw_text"]).strip()
            oid = str(row["opaque_id"])
            parsed = _extract_json_obj(adj_prefill + dec)
            active_list: list[str] = []
            retracted_list: list[str] = []
            parse_ok = False
            if isinstance(parsed, dict):
                a_raw = parsed.get("active_statements")
                r_raw = parsed.get("retracted_statements")
                if isinstance(a_raw, list):
                    active_list = [str(s).strip() for s in a_raw if str(s).strip()]
                    parse_ok = bool(active_list)
                if isinstance(r_raw, list):
                    retracted_list = [str(s).strip() for s in r_raw if str(s).strip()]
            clauses = segment_into_clauses(raw)
            if not active_list:
                active_list = [c.text for c in clauses if len(c.text.split()) >= 3] or [raw]
            # Guardrail determinista sobre el gold: conservar literales/prohibiciones no retractadas
            for c in clauses:
                inv = extract_invariants(c.text)
                if not (inv.literals or inv.prohibition_cues):
                    continue
                if retracted_list and _clause_covered_by_statements(c.text, retracted_list):
                    continue
                if not _clause_covered_by_statements(c.text, active_list):
                    active_list.append(c.text)
            active_units = [
                {
                    "text": s,
                    "critical": bool(extract_invariants(s).prohibition_cues or extract_invariants(s).literals),
                }
                for s in active_list
            ]
            private_items[oid] = {
                "active_units": active_units,
                "superseded_units": retracted_list,
                "parse_ok": parse_ok,
            }

        # 2. Generar gold_rewrite autonomo para todos los items de blind_ctx (CANARD + private_recovered_ctx)
        all_ctx = []
        for r in canard_rows:
            all_ctx.append((r["id"], r["history"], r["raw_text"]))
        for r in rec_rows:
            all_ctx.append((r["opaque_id"], r["history"], r["raw_text"]))

        prompts_ctx = []
        for _, hist, qtxt in all_ctx:
            hist_str = "\n".join(f"{m['role']}: {m['text'][:350]}" for m in hist[-4:])
            prompts_ctx.append(
                _apply_chat(
                    tok,
                    [
                        {"role": "system", "content": GOLD_REWRITE_SYSTEM_PROMPT},
                        {"role": "user", "content": f"Historial:\n{hist_str}\n\nUltimo turno:\n{qtxt}"},
                    ],
                )
            )
        outs_ctx = _generate_batch(tok, model, prompts_ctx, max_new_tokens=220, batch_size=8)
        for (cid, _, orig_q), (dec, _, _) in zip(all_ctx, outs_ctx):
            rw = _strip_think(dec).strip().strip('"').strip()
            ctx_rewrites[cid] = rw if len(rw.split()) >= 3 else orig_q
    finally:
        del tok, model
        _free_vram()

    parsed_ok_n = sum(1 for v in private_items.values() if v.get("parse_ok"))
    ret_n = sum(1 for v in private_items.values() if v.get("superseded_units"))
    print(f"  [GOLD] Adjudicated {len(private_items)} private items (parse_ok={parsed_ok_n}, with_retracted={ret_n}) and {len(ctx_rewrites)} ctx rewrites", flush=True)
    result = {
        "adjudicator_model": GOLD_ADJUDICATOR_MODEL,
        "private_items": private_items,
        "ctx_rewrites": ctx_rewrites,
    }
    adj_path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return result


def _build_gate1_datasets(private_dir: pathlib.Path, cache_dir: pathlib.Path) -> dict[str, Any]:
    bench_path = cache_dir / "gate1_bench_frozen_v2.json"
    if bench_path.exists():
        bench = json.loads(bench_path.read_text(encoding="utf-8"))
        print(
            f"[DATA] Loaded frozen v2 bench: primary={len(bench['primary'])}, "
            f"clean_ctrl={len(bench['clean_ctrl'])}, blind_ctx={len(bench['blind_ctx'])}",
            flush=True,
        )
        return bench

    rng = random.Random(SEED)
    primary: list[dict[str, Any]] = []
    clean_ctrl: list[dict[str, Any]] = []
    canard_rows: list[dict[str, Any]] = []
    blind_ctx: list[dict[str, Any]] = []

    # 1. addyo07/dictation-disfluency-english
    print("[DATA] Loading addyo07/dictation-disfluency-english gold JSONLs...", flush=True)
    rows_add = []
    for fname in ("data/gold/desktop_gold_v1.jsonl", "data/gold/real_speech_holdout_v2.jsonl"):
        local_f = hf_hub_download(repo_id="addyo07/dictation-disfluency-english", filename=fname, repo_type="dataset")
        for ln in pathlib.Path(local_f).read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rows_add.append(json.loads(ln))
    disf_add = [r for r in rows_add if str(r.get("category", "")).upper() != "CLEAN" and r.get("raw_text") and r.get("clean_text") and len(str(r["raw_text"]).split()) >= 8]
    clean_add = [r for r in rows_add if str(r.get("category", "")).upper() == "CLEAN" and r.get("raw_text") and len(str(r["raw_text"]).split()) >= 6]
    rng.shuffle(disf_add)
    rng.shuffle(clean_add)
    for i, r in enumerate(disf_add[:40], start=1):
        raw = str(r["raw_text"]).strip()
        clean = str(r["clean_text"]).strip()
        cl_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if len(s.strip().split()) >= 3] or [clean]
        primary.append({
            "id": f"PUB_ADD_{i:03d}",
            "source": "dictation_disfluency_en",
            "lang": "en",
            "raw_text": raw,
            "active_units": [{"text": s, "critical": bool(extract_invariants(s).prohibition_cues or extract_invariants(s).literals)} for s in cl_sents],
            "superseded_units": [],
            "reference_clean": clean,
        })
    for i, r in enumerate(clean_add[:15], start=1):
        txt = str(r["raw_text"]).strip()
        clean_ctrl.append({
            "id": f"CLEAN_ADD_{i:03d}",
            "source": "dictation_disfluency_en_clean",
            "lang": "en",
            "raw_text": txt,
            "active_units": [{"text": txt, "critical": True}],
        })

    # 2. google-research-datasets/disfl_qa (30 items)
    print("[DATA] Loading google-research-datasets/disfl_qa...", flush=True)
    ds_dqa = load_dataset("google-research-datasets/disfl_qa", split="validation")
    dqa_rows = [r for r in ds_dqa if r.get("disfluent question") and r.get("original question")]
    rng.shuffle(dqa_rows)
    for i, r in enumerate(dqa_rows[:30], start=1):
        raw = str(r["disfluent question"]).strip()
        clean = str(r["original question"]).strip()
        raw_low = set(re.findall(r"[a-z0-9]+", raw.lower()))
        cl_low = set(re.findall(r"[a-z0-9]+", clean.lower()))
        retracted_words = [w for w in raw.split() if re.sub(r"\W+", "", w.lower()) in (raw_low - cl_low)]
        sup = [" ".join(retracted_words)] if len(retracted_words) >= 3 else []
        primary.append({
            "id": f"PUB_DQA_{i:03d}",
            "source": "disfl_qa",
            "lang": "en",
            "raw_text": raw,
            "active_units": [{"text": clean, "critical": True}],
            "superseded_units": sup,
            "reference_clean": clean,
        })

    # 3. IFEval (20 con autorrectificacion inyectada + 15 limpios)
    print("[DATA] Loading google/IFEval...", flush=True)
    if_path = hf_hub_download(repo_id="google/IFEval", filename="ifeval_input_data.jsonl", repo_type="dataset")
    ds_if_en = [json.loads(l) for l in pathlib.Path(if_path).read_text(encoding="utf-8").splitlines() if l.strip()]
    rng.shuffle(ds_if_en)
    if_clean_added = 0
    for r in ds_if_en:
        if if_clean_added >= 15:
            break
        txt = str(r.get("prompt", "")).strip()
        if not txt or len(txt.split()) > 120:
            continue
        if_clean_added += 1
        clean_ctrl.append({
            "id": f"CLEAN_IF_{if_clean_added:03d}",
            "source": "ifeval_clean",
            "lang": "en",
            "raw_text": txt,
            "active_units": [{"text": s.strip(), "critical": True} for s in re.split(r"(?<=[.!?])\s+", txt) if len(s.strip().split()) >= 3][:6] or [{"text": txt, "critical": True}],
        })
    retracted_templates = [
        ("Respond in exactly 2 sentences", "no, espera, olvida lo de 2 frases, mejor sigue la instrucción original"),
        ("Write the entire answer in uppercase", "scratch that, ignore the uppercase requirement, actually follow the real instruction below"),
        ("Include a JSON block with key alpha=99", "mejor dicho no, descarta lo de alpha=99 y haz exactamente esto"),
    ]
    used_if = 0
    for r in ds_if_en[20:140]:
        if used_if >= 20:
            break
        base = str(r.get("prompt", "")).strip()
        if not (12 <= len(base.split()) <= 100):
            continue
        used_if += 1
        fake_old, repair_phrase = retracted_templates[used_if % len(retracted_templates)]
        raw = f"eh, {fake_old}, {repair_phrase}: {base}"
        cl_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", base) if len(s.strip().split()) >= 3][:5] or [base]
        primary.append({
            "id": f"PUB_IFD_{used_if:03d}",
            "source": "ifeval_injected_repair",
            "lang": "en",
            "raw_text": raw,
            "active_units": [{"text": s, "critical": True} for s in cl_sents],
            "superseded_units": [fake_old],
            "reference_clean": base,
        })

    # 4. Cargar PRIVATE-SPOKEN-CORPUS (60 estratificados) y pares reales de contexto
    priv_raw_path = private_dir / "private_raw_sample.jsonl"
    priv_rows = [json.loads(l) for l in priv_raw_path.read_text(encoding="utf-8").splitlines() if l.strip()] if priv_raw_path.exists() else []

    print("[DATA] Loading DeepPavlov/canard (queries + qrels + corpus)...", flush=True)
    ds_can_q = list(load_dataset("DeepPavlov/canard", "queries", split="validation"))
    ds_can_c = {str(r["id"]): str(r["text"]) for r in load_dataset("DeepPavlov/canard", "corpus", split="validation")}
    ds_can_qr = {}
    for r in load_dataset("DeepPavlov/canard", "qrels", split="validation"):
        qid = str(r.get("query-id", ""))
        cid = str(r.get("corpus-id", ""))
        if qid and cid and qid not in ds_can_qr:
            ds_can_qr[qid] = cid
    can_filtered = []
    for r in ds_can_q:
        qid = str(r.get("id", ""))
        qtxt = str(r.get("text", "")).strip()
        hist_str = str(r.get("history", "")).strip()
        cid = ds_can_qr.get(qid, "")
        gold_ans = ds_can_c.get(cid, "").strip()
        if qtxt and hist_str and gold_ans and len(gold_ans.split()) >= 2:
            can_filtered.append({"question": qtxt, "history": hist_str, "gold_answer": gold_ans})
    rng.shuffle(can_filtered)
    for i, r in enumerate(can_filtered[:40], start=1):
        hist_lines = [ln.strip() for ln in re.split(r"(?<=[.?!])\s+", r["history"]) if ln.strip()]
        if len(hist_lines) >= 2:
            hist = [{"role": "user" if j % 2 == 0 else "assistant", "text": ln[:500]} for j, ln in enumerate(hist_lines[-4:])]
        else:
            hist = [{"role": "user", "text": r["history"][:800]}]
        canard_rows.append({
            "id": f"CTX_CAN_{i:03d}",
            "source": "canard",
            "lang": "en",
            "history": hist,
            "raw_text": r["question"],
            "canard_evidence": r["gold_answer"],
        })

    rec_path = private_dir / "recovered_context_pairs.jsonl"
    rec_selected: list[dict[str, Any]] = []
    if rec_path.exists():
        rec_rows = [json.loads(l) for l in rec_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        rec_rows.sort(key=lambda x: (len(extract_invariants(x["raw_text"]).deictic_anchors) > 0, len(x["raw_text"].split())), reverse=True)
        rec_selected = rec_rows[:20]

    # Adjudicacion independiente de gold privado + gold_rewrite autonomo para blind_ctx
    adj = _adjudicate_private_gold(priv_rows, rec_selected, canard_rows, cache_dir)

    for r in priv_rows:
        oid = str(r["opaque_id"])
        raw = str(r["raw_text"]).strip()
        item_adj = adj["private_items"][oid]
        primary.append({
            "id": oid,
            "source": "private_spoken_corpus",
            "lang": "es",
            "raw_text": raw,
            "active_units": item_adj["active_units"],
            "superseded_units": item_adj["superseded_units"],
            "reference_clean": "",
        })

    for r in canard_rows:
        blind_ctx.append({
            "id": r["id"],
            "source": "canard",
            "lang": "en",
            "history": r["history"],
            "raw_text": r["raw_text"],
            "gold_rewrite": adj["ctx_rewrites"].get(r["id"], r["raw_text"]),
            "canard_evidence": r["canard_evidence"],
        })

    real_added = 0
    for r in rec_selected:
        real_added += 1
        oid = str(r["opaque_id"])
        blind_ctx.append({
            "id": oid,
            "source": "private_recovered_ctx",
            "lang": "es",
            "history": r["history"],
            "raw_text": r["raw_text"],
            "gold_rewrite": adj["ctx_rewrites"].get(oid, r["raw_text"]),
        })

    if real_added < 20:
        try:
            ds_mc = list(load_dataset("ScaleAI/MultiChallenge", split="train"))
            rng.shuffle(ds_mc)
            for r in ds_mc:
                if real_added >= 20:
                    break
                conv = r.get("CONVERSATION") or r.get("conversation") or []
                if isinstance(conv, list) and len(conv) >= 3 and conv[-1].get("role") == "user":
                    real_added += 1
                    hist = [{"role": m.get("role", "user"), "text": str(m.get("content", ""))[:600]} for m in conv[-5:-1]]
                    qtxt = str(conv[-1].get("content", "")).strip()
                    blind_ctx.append({
                        "id": f"CTX_MC_{real_added:03d}",
                        "source": "multichallenge",
                        "lang": "en",
                        "history": hist,
                        "raw_text": qtxt,
                        "gold_rewrite": qtxt,
                    })
        except Exception as e:
            print("[WARN] MultiChallenge fallback skipped:", e, flush=True)

    bench = {
        "version": "v2",
        "gold_adjudicator": GOLD_ADJUDICATOR_MODEL,
        "primary": primary,
        "clean_ctrl": clean_ctrl,
        "blind_ctx": blind_ctx,
    }
    bench_path.write_text(json.dumps(bench, ensure_ascii=False), encoding="utf-8")
    print(f"[DATA] Frozen v2 bench built: primary={len(primary)}, clean_ctrl={len(clean_ctrl)}, blind_ctx={len(blind_ctx)}", flush=True)
    return bench


def _run_a3_batch(
    tok,
    model,
    items: list[dict[str, Any]],
    *,
    batch_size: int = 8,
    history_hints: list[str] | None = None,
    preserve_deictics: bool = True,
):
    """Ejecuta A3 saltando GPU en passthroughs deterministas y usando prefill JSON compacto."""
    n = len(items)
    clauses_list = [segment_into_clauses(it["raw_text"]) for it in items]
    compiled_all: list[str] = [""] * n
    irs_all: list[SemanticIR | None] = [None] * n
    reps_all: list[Any] = [None] * n

    llm_indices: list[int] = []
    prompts: list[str] = []
    for idx, item in enumerate(items):
        raw_text = item["raw_text"]
        clauses = clauses_list[idx]
        hh = history_hints[idx] if history_hints else ""
        if not hh and should_passthrough(raw_text, clauses, None):
            repaired, report = verify_and_repair_ir(raw_text, clauses, None, preserve_deictics=preserve_deictics)
            compiled = compile_ir(repaired, "F2_TYPED_MARKDOWN", report=report, raw_text=raw_text)
            compiled_all[idx] = compiled
            irs_all[idx] = repaired
            reps_all[idx] = report
            continue
        clause_block = format_clauses_for_prompt(clauses)
        user_parts = []
        if hh:
            user_parts.append(f"Contexto previo breve (solo para desambiguar, NO lo copies):\n{hh}")
        user_parts.append(f"Clausulas del dictado:\n{clause_block}")
        msgs = [
            {"role": "system", "content": A3_SYSTEM_PROMPT},
            {"role": "user", "content": "\n\n".join(user_parts)},
        ]
        prompts.append(_apply_chat(tok, msgs) + A3_JSON_PREFILL)
        llm_indices.append(idx)

    raw_outs = _generate_batch(tok, model, prompts, max_new_tokens=900, batch_size=batch_size)
    in_t = out_t = parsed_ok = 0
    for idx, (raw_out, i_t, o_t) in zip(llm_indices, raw_outs):
        in_t += i_t
        out_t += o_t
        raw_text = items[idx]["raw_text"]
        parsed = _extract_json_obj(A3_JSON_PREFILL + raw_out)
        ir = None
        if parsed is not None:
            try:
                ir = SemanticIR.model_validate(parsed)
                parsed_ok += 1
            except ValidationError:
                ir = None
        repaired, report = verify_and_repair_ir(raw_text, clauses_list[idx], ir, preserve_deictics=preserve_deictics)
        compiled = compile_ir(repaired, "F2_TYPED_MARKDOWN", report=report, raw_text=raw_text)
        compiled_all[idx] = compiled
        irs_all[idx] = repaired
        reps_all[idx] = report

    return compiled_all, irs_all, reps_all, in_t, out_t, parsed_ok


def _download_and_extract(url: str, dest_dir: pathlib.Path) -> None:
    tmp_tgz = dest_dir / pathlib.Path(url).name
    print(f"[DL] {url}", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=180) as resp, open(tmp_tgz, "wb") as f:
        shutil.copyfileobj(resp, f)
    with tarfile.open(tmp_tgz, "r:*") as tf:
        try:
            tf.extractall(dest_dir, filter="data")
        except TypeError:
            tf.extractall(dest_dir)
    tmp_tgz.unlink(missing_ok=True)


def _find_llama_server_and_ld_path(base_dir: pathlib.Path) -> tuple[pathlib.Path | None, str]:
    bins = sorted(base_dir.rglob("llama-server"))
    bin_path = next((p for p in bins if p.is_file()), None)
    so_dirs = sorted({str(p.parent) for p in base_dir.rglob("*.so*")})
    if bin_path is not None:
        bin_path.chmod(0o755)
        if str(bin_path.parent) not in so_dirs:
            so_dirs.insert(0, str(bin_path.parent))
    existing = os.environ.get("LD_LIBRARY_PATH", "")
    if existing:
        so_dirs.append(existing)
    return bin_path, ":".join(so_dirs)


def _ensure_llama_server(llama_dir: pathlib.Path) -> tuple[pathlib.Path, str]:
    llama_dir.mkdir(parents=True, exist_ok=True)
    marker = llama_dir / ".cuda_variant"
    # Driver Colab A100 reporta CUDA 13.0 -> usar cuda-12.8-x64 (evita PTX unsupported toolchain de cuda-13.5)
    for cuda_variant in ("cuda-12.8-x64", "cuda-13.5-x64"):
        bin_path, ld_path = _find_llama_server_and_ld_path(llama_dir)
        cur_variant = marker.read_text(encoding="utf-8").strip() if marker.exists() else ""
        if bin_path is not None and cur_variant == cuda_variant:
            env = os.environ.copy()
            env["LD_LIBRARY_PATH"] = ld_path
            probe = subprocess.run([str(bin_path), "--version"], env=env, capture_output=True, text=True, timeout=20)
            if probe.returncode == 0:
                print(f"[LLAMA] Ready ({cuda_variant}): {bin_path} | {(probe.stdout or probe.stderr).splitlines()[0][:120]}", flush=True)
                return bin_path, ld_path
            print(f"[LLAMA] Existing binary failed --version (rc={probe.returncode}): {(probe.stderr or probe.stdout)[:240]}", flush=True)

        shutil.rmtree(llama_dir, ignore_errors=True)
        llama_dir.mkdir(parents=True, exist_ok=True)
        base_url = f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_CPP_TAG}"
        _download_and_extract(f"{base_url}/llama-{LLAMA_CPP_TAG}-bin-ubuntu-{cuda_variant}.tar.gz", llama_dir)
        _download_and_extract(f"{base_url}/cudart-llama-{LLAMA_CPP_TAG}-bin-ubuntu-{cuda_variant}.tar.gz", llama_dir)
        bin_path, ld_path = _find_llama_server_and_ld_path(llama_dir)
        if bin_path is not None:
            env = os.environ.copy()
            env["LD_LIBRARY_PATH"] = ld_path
            probe = subprocess.run([str(bin_path), "--version"], env=env, capture_output=True, text=True, timeout=20)
            if probe.returncode == 0:
                marker.write_text(cuda_variant, encoding="utf-8")
                print(f"[LLAMA] Installed {cuda_variant}: {(probe.stdout or probe.stderr).splitlines()[0][:120]}", flush=True)
                return bin_path, ld_path
            print(f"[LLAMA] {cuda_variant} failed --version (rc={probe.returncode}): {(probe.stderr or probe.stdout)[:240]}", flush=True)
    raise RuntimeError(f"llama-server {LLAMA_CPP_TAG} no pudo ejecutarse ni con cuda-12.8-x64 ni con cuda-13.5-x64")


def _http_post_json(url: str, payload: dict[str, Any], timeout: int = 180) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _run_qwen4_gguf_arm(
    primary: list[dict[str, Any]],
    clean_ctrl: list[dict[str, Any]],
    blind_ctx: list[dict[str, Any]],
    cache_dir: pathlib.Path,
) -> dict[str, Any]:
    """Ejecuta Qwen/Qwen4-35B-A3B (UD-IQ4_XS 29.84 GiB) con llama.cpp b13879 y gramatica JSON estricta."""
    t0 = time.time()
    os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"
    try:
        import hf_transfer  # noqa: F401
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "hf_transfer"], check=False)

    llama_bin, ld_path = _ensure_llama_server(pathlib.Path("/content/llama_cpp"))

    shard_paths = []
    for rel_name in QWEN4_GGUF_SHARDS:
        print(f"[DL] {QWEN4_GGUF_REPO} :: {rel_name}...", flush=True)
        local_path = hf_hub_download(repo_id=QWEN4_GGUF_REPO, filename=rel_name, repo_type="model")
        shard_paths.append(local_path)
    shard1 = shard_paths[0]
    _free_vram()

    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = ld_path
    schema_flat = flat_ir_json_schema()
    log_path = pathlib.Path("/content/llama_server.log")

    def _start_server(include_reasoning_budget: bool) -> subprocess.Popen[str]:
        cmd = [
            str(llama_bin),
            "-m", shard1,
            "--host", "127.0.0.1",
            "--port", "18080",
            "-ngl", "999",
            "-c", "16384",
            "-np", "4",
        ]
        if include_reasoning_budget:
            cmd.extend(["--reasoning-budget", "0"])
        print(f"[LLAMA] Starting: {' '.join(cmd)}", flush=True)
        lf = open(log_path, "w", encoding="utf-8")
        proc = subprocess.Popen(cmd, env=env, stdout=lf, stderr=subprocess.STDOUT, text=True)
        deadline = time.time() + 210
        while time.time() < deadline:
            if proc.poll() is not None:
                lf.close()
                tail = log_path.read_text(encoding="utf-8", errors="replace")[-1200:]
                raise RuntimeError(f"llama-server exited early rc={proc.returncode}: {tail}")
            try:
                with urllib.request.urlopen("http://127.0.0.1:18080/health", timeout=3) as r:
                    if r.status == 200:
                        print("[LLAMA] Health check OK (200)", flush=True)
                        return proc
            except Exception:
                time.sleep(2)
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        lf.close()
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-1200:]
        raise RuntimeError(f"llama-server health check timed out: {tail}")

    try:
        proc = _start_server(include_reasoning_budget=True)
    except RuntimeError as err:
        if "reasoning-budget" in str(err) or "unknown argument" in str(err).lower() or "invalid argument" in str(err).lower():
            print("[LLAMA] Retrying without --reasoning-budget...", flush=True)
            proc = _start_server(include_reasoning_budget=False)
        else:
            raise

    def _run_split(items: list[dict[str, Any]], label: str) -> tuple[list[str], list[Any], int, int, int]:
        n = len(items)
        clauses_list = [segment_into_clauses(it["raw_text"]) for it in items]
        compiled_all = [""] * n
        reps_all: list[Any] = [None] * n
        to_call: list[int] = []
        for idx, item in enumerate(items):
            if should_passthrough(item["raw_text"], clauses_list[idx], None):
                repaired, report = verify_and_repair_ir(item["raw_text"], clauses_list[idx], None, preserve_deictics=True)
                compiled_all[idx] = compile_ir(repaired, "F2_TYPED_MARKDOWN", report=report, raw_text=item["raw_text"])
                reps_all[idx] = report
            else:
                to_call.append(idx)

        def _worker(idx: int) -> tuple[int, str, Any, int, int, bool]:
            raw_text = items[idx]["raw_text"]
            clauses = clauses_list[idx]
            payload = {
                "messages": [
                    {"role": "system", "content": A3_SYSTEM_PROMPT},
                    {"role": "user", "content": f"Clausulas del dictado:\n{format_clauses_for_prompt(clauses)}"},
                ],
                "temperature": 0.0,
                "seed": SEED,
                "max_tokens": 900,
                "chat_template_kwargs": {"enable_thinking": False},
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": "SemanticIR", "strict": True, "schema": schema_flat},
                },
            }
            resp = _http_post_json("http://127.0.0.1:18080/v1/chat/completions", payload, timeout=180)
            content = resp["choices"][0]["message"].get("content") or ""
            usage = resp.get("usage") or {}
            in_tok = int(usage.get("prompt_tokens", 0))
            out_tok = int(usage.get("completion_tokens", 0))
            parsed = _extract_json_obj(content)
            ir = None
            ok = False
            if parsed is not None:
                try:
                    ir = SemanticIR.model_validate(parsed)
                    ok = True
                except ValidationError:
                    ir = None
            repaired, report = verify_and_repair_ir(raw_text, clauses, ir, preserve_deictics=True)
            compiled = compile_ir(repaired, "F2_TYPED_MARKDOWN", report=report, raw_text=raw_text)
            return idx, compiled, report, in_tok, out_tok, ok

        in_t = out_t = ok_t = 0
        print(f"[RUN] Qwen4-35B-A3B 4-bit :: {label} (llm_calls={len(to_call)}, passthrough={n - len(to_call)})...", flush=True)
        with ThreadPoolExecutor(max_workers=4) as ex:
            for idx, compiled, report, i_t, o_t, ok in ex.map(_worker, to_call):
                compiled_all[idx] = compiled
                reps_all[idx] = report
                in_t += i_t
                out_t += o_t
                ok_t += int(ok)
        return compiled_all, reps_all, in_t, out_t, ok_t

    try:
        p_outs, p_reps, pi, po, pok = _run_split(primary, "primary")
        c_outs, _, ci, co, _ = _run_split(clean_ctrl, "clean_ctrl")
        b_outs, _, _, _, bok = _run_split(blind_ctx, "blind_ctx")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except Exception:
            proc.kill()
        _free_vram()
        print("[LLAMA] Server stopped and VRAM released", flush=True)

    meta = {
        "in_tok": pi + ci,
        "out_tok": po + co,
        "elapsed_s": round(time.time() - t0, 1),
        "parsed_ok": pok,
        "blind_parsed_ok": bok,
        "fallbacks": sum(int(r.fallback_to_raw) for r in p_reps),
        "passthroughs": sum(int(r.passthrough) for r in p_reps),
        "repaired_literal_items": sum(int(bool(r.repaired_literal_units)) for r in p_reps),
        "repaired_prohibition_items": sum(int(bool(r.repaired_prohibition_units)) for r in p_reps),
        "repaired_deictic_items": sum(int(bool(r.repaired_deictic_units)) for r in p_reps),
        "model": f"{QWEN4_GGUF_REPO}:UD-IQ4_XS",
        "engine": f"llama.cpp-{LLAMA_CPP_TAG}-json_schema_gbnf",
    }
    print(f"  [QWEN4-35B-A3B] done in {meta['elapsed_s']}s | ok={pok} fb={meta['fallbacks']} pt={meta['passthroughs']}", flush=True)
    return {
        "primary": p_outs,
        "clean_ctrl": c_outs,
        "blind_a3_qwen4_guarded": b_outs,
        "meta": meta,
    }


def _score_minicheck_batch(tok, model, pairs: list[tuple[str, str]], batch_size: int = 4) -> list[float]:
    """Normalización local de la masa del primer token entre variantes de Yes y No."""
    from src.eval.minicheck_tokens import YES, NO, encode_batch, tokenizer

    backend = tokenizer()
    yes_ids, no_ids = YES.values(), NO.values()
    valid_indices = [i for i, (d, c) in enumerate(pairs) if d.strip() and c.strip()]
    probs = [0.0] * len(pairs)
    prompts = []
    for i in valid_indices:
        doc, claim = pairs[i]
        user_msg = f"Document: {doc[:3000]}\nClaim: {claim[:550]}"
        prompts.append(
            tok.apply_chat_template(
                [{"role": "system", "content": MINICHECK_SYS}, {"role": "user", "content": user_msg}],
                tokenize=False,
                add_generation_prompt=True,
            )
        )
    for start in range(0, len(prompts), batch_size):
        chunk = prompts[start : start + batch_size]
        ids, mask = encode_batch(backend, chunk)
        inputs = {
            "input_ids": torch.tensor(ids, dtype=torch.long, device="cuda:0"),
            "attention_mask": torch.tensor(mask, dtype=torch.long, device="cuda:0"),
        }
        with torch.no_grad():
            # Una sola pasada de clasificación. No se reutiliza el estado de generación.
            # La copia libera los logits de los demás tokens antes del siguiente lote.
            logits = model(**inputs, use_cache=False).logits[:, -1, :].contiguous().float()
            if not torch.isfinite(logits).all():
                raise ValueError("El evaluador produjo logits no finitos")
            lprobs = torch.log_softmax(logits, dim=-1)
            for j in range(len(chunk)):
                p_yes = sum(math.exp(float(lprobs[j, idx])) for idx in yes_ids)
                p_no = sum(math.exp(float(lprobs[j, idx])) for idx in no_ids)
                denom = p_yes + p_no
                probs[valid_indices[start + j]] = (p_yes / denom) if denom > 1e-8 else p_yes
            del inputs, logits, lprobs
    return probs


def _deterministic_liec_and_per(raw_text: str, out_text: str) -> tuple[float, int]:
    inv = extract_invariants(raw_text)
    if not inv.literals:
        liec = 1.0
    else:
        hits = sum(1 for lit in inv.literals if literal_present(lit, out_text))
        liec = hits / len(inv.literals)
    per = 0
    for cue in inv.prohibition_cues:
        if cue in ("no_modifiques", "no_subas", "solo_lectura", "preguntame_antes", "prohibido", "nunca_jamas", "do_not"):
            if not prohibition_label_present(cue, out_text):
                per = 1
                break
    return liec, per


def _deterministic_dcr(raw_text: str, out_text: str) -> int:
    inv = extract_invariants(raw_text)
    if not inv.deictic_anchors:
        return 0
    out_norm = normalize_for_match(out_text)
    for d in inv.deictic_anchors:
        if normalize_for_match(d) not in out_norm:
            return 1
    return 0


def _valid_cached_arm(entry: Any, n_primary: int, n_clean: int, *, check_unclosed_think: bool = False) -> bool:
    if not isinstance(entry, dict):
        return False
    p = entry.get("primary")
    c = entry.get("clean_ctrl")
    if not isinstance(p, list) or not isinstance(c, list):
        return False
    if len(p) != n_primary or len(c) != n_clean:
        return False
    if check_unclosed_think:
        for s in p + c:
            if isinstance(s, str) and "<think>" in s and "</think>" not in s:
                return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--private-dir", type=pathlib.Path, required=True)
    parser.add_argument("--cache-dir", type=pathlib.Path, default=pathlib.Path("/content/gate1_cache"))
    parser.add_argument("--output-json", type=pathlib.Path, required=True)
    parser.add_argument("--skip-gemma", action="store_true")
    parser.add_argument("--skip-qwen4", action="store_true")
    parser.add_argument("--score-only", action="store_true",
                        help="Puntúa el piloto v2 completo ya generado, sin modificar la caché.")
    args = parser.parse_args()

    if args.score_only:
        from scripts.verify_gate1_cache import verify

        if args.skip_qwen4 or args.skip_gemma:
            parser.error("--score-only requiere las ocho configuraciones originales")
        verify(args.cache_dir)
        bench = json.loads((args.cache_dir / "gate1_bench_frozen_v2.json").read_text(encoding="utf-8"))
        gens = json.loads((args.cache_dir / "gate1_generations.json").read_text(encoding="utf-8"))
        print("[CACHE] Alineación validada. Solo puntuación del banco v2.", flush=True)
        return _score_gate1(args, bench, gens)

    args.cache_dir.mkdir(parents=True, exist_ok=True)
    bench = _build_gate1_datasets(args.private_dir, args.cache_dir)
    primary = bench["primary"]
    clean_ctrl = bench["clean_ctrl"]
    blind_ctx = bench["blind_ctx"]
    blind_ids = [x["id"] for x in blind_ctx]

    gen_cache_path = args.cache_dir / "gate1_generations.json"
    old_gens: dict[str, Any] = json.loads(gen_cache_path.read_text(encoding="utf-8")) if gen_cache_path.exists() else {}
    gens: dict[str, Any] = {}

    # Reutilizar solo brazos base validos si coinciden longitudes y sin <think> sin cerrar; limpiar todo A3_* previo
    for k in ("A0_RAW", "A1_LEXICAL_ONLY", "A2_MUESLI_V15", "A2_FREE_QWEN35_4B"):
        if k in old_gens and _valid_cached_arm(
            old_gens[k],
            len(primary),
            len(clean_ctrl),
            check_unclosed_think=(k == "A2_FREE_QWEN35_4B"),
        ):
            gens[k] = old_gens[k]
            print(f"[CACHE] Reusing valid {k}", flush=True)

    def _save_gens() -> None:
        gen_cache_path.write_text(json.dumps(gens, ensure_ascii=False), encoding="utf-8")

    # EXP-001: A0_RAW
    if "A0_RAW" not in gens:
        gens["A0_RAW"] = {
            "primary": [run_a0_raw(x["raw_text"]) for x in primary],
            "clean_ctrl": [run_a0_raw(x["raw_text"]) for x in clean_ctrl],
            "meta": {"in_tok": 0, "out_tok": 0, "fallbacks": 0, "passthroughs": len(primary)},
        }
        _save_gens()

    # EXP-002: A1_LEXICAL_ONLY
    if "A1_LEXICAL_ONLY" not in gens:
        gens["A1_LEXICAL_ONLY"] = {
            "primary": [run_a1_lexical_only(x["raw_text"]) for x in primary],
            "clean_ctrl": [run_a1_lexical_only(x["raw_text"]) for x in clean_ctrl],
            "meta": {"in_tok": 0, "out_tok": 0, "fallbacks": 0, "passthroughs": 0},
        }
        _save_gens()

    # EXP-003: A2_MUESLI_V15
    if "A2_MUESLI_V15" not in gens:
        t0 = time.time()
        tok, model = _load_lm("Muesli-HQ/qwen35-2b-muesli-cleanup-v15-bf16")
        p_res = _generate_batch(tok, model, [build_muesli_v15_prompt(x["raw_text"]) for x in primary], max_new_tokens=320, batch_size=16, stop_strings=["<|im_end|>"])
        c_res = _generate_batch(tok, model, [build_muesli_v15_prompt(x["raw_text"]) for x in clean_ctrl], max_new_tokens=320, batch_size=16, stop_strings=["<|im_end|>"])
        gens["A2_MUESLI_V15"] = {
            "primary": [r[0] for r in p_res],
            "clean_ctrl": [r[0] for r in c_res],
            "meta": {"in_tok": sum(r[1] for r in p_res + c_res), "out_tok": sum(r[2] for r in p_res + c_res), "elapsed_s": round(time.time() - t0, 1), "model": "Muesli-HQ/qwen35-2b-muesli-cleanup-v15-bf16"},
        }
        print(f"  [MUESLI] done in {gens['A2_MUESLI_V15']['meta']['elapsed_s']}s", flush=True)
        _save_gens()
        del tok, model
        _free_vram()

    # EXP-004 & EXP-005: Qwen3.5-4B (A2_FREE + A3_QWEN35_4B con prefill JSON y coercion robusta)
    need_blind_free = (
        "A2_FREE_QWEN35_4B" not in gens
        or len(gens["A2_FREE_QWEN35_4B"].get("blind_free", [])) != len(blind_ctx)
        or gens["A2_FREE_QWEN35_4B"].get("blind_ids") != blind_ids
    )
    if "A2_FREE_QWEN35_4B" not in gens or need_blind_free or "A3_QWEN35_4B" not in gens:
        tok, model = _load_lm("Qwen/Qwen3.5-4B")
        try:
            if "A2_FREE_QWEN35_4B" not in gens:
                t0 = time.time()
                print("[RUN] A2_FREE_QWEN35_4B (batched)...", flush=True)
                p_res = _generate_batch(tok, model, [_apply_chat(tok, build_a2_free_prompt(x["raw_text"])) for x in primary], max_new_tokens=384, batch_size=16)
                c_res = _generate_batch(tok, model, [_apply_chat(tok, build_a2_free_prompt(x["raw_text"])) for x in clean_ctrl], max_new_tokens=384, batch_size=16)
                b_res = _generate_batch(tok, model, [_apply_chat(tok, build_a2_free_prompt(x["raw_text"])) for x in blind_ctx], max_new_tokens=256, batch_size=16)
                gens["A2_FREE_QWEN35_4B"] = {
                    "primary": [_strip_think(r[0]) for r in p_res],
                    "clean_ctrl": [_strip_think(r[0]) for r in c_res],
                    "blind_free": [_strip_think(r[0]) for r in b_res],
                    "blind_ids": blind_ids,
                    "meta": {"in_tok": sum(r[1] for r in p_res + c_res), "out_tok": sum(r[2] for r in p_res + c_res), "elapsed_s": round(time.time() - t0, 1), "model": "Qwen/Qwen3.5-4B"},
                }
                print(f"  [A2_FREE_4B] done in {gens['A2_FREE_QWEN35_4B']['meta']['elapsed_s']}s", flush=True)
                _save_gens()
            elif need_blind_free:
                print(f"[RUN] A2_FREE_QWEN35_4B blind_free refresh (n={len(blind_ctx)})...", flush=True)
                b_res = _generate_batch(tok, model, [_apply_chat(tok, build_a2_free_prompt(x["raw_text"])) for x in blind_ctx], max_new_tokens=256, batch_size=16)
                gens["A2_FREE_QWEN35_4B"]["blind_free"] = [_strip_think(r[0]) for r in b_res]
                gens["A2_FREE_QWEN35_4B"]["blind_ids"] = blind_ids
                _save_gens()

            if "A3_QWEN35_4B" not in gens:
                t0 = time.time()
                print("[RUN] A3_QWEN35_4B (prefill JSON + skip passthroughs)...", flush=True)
                p_outs, _, p_reps, pi, po, pok = _run_a3_batch(tok, model, primary, batch_size=12)
                c_outs, _, _, ci, co, _ = _run_a3_batch(tok, model, clean_ctrl, batch_size=12)
                gens["A3_QWEN35_4B"] = {
                    "primary": p_outs,
                    "clean_ctrl": c_outs,
                    "meta": {
                        "in_tok": pi + ci,
                        "out_tok": po + co,
                        "elapsed_s": round(time.time() - t0, 1),
                        "parsed_ok": pok,
                        "fallbacks": sum(int(r.fallback_to_raw) for r in p_reps),
                        "passthroughs": sum(int(r.passthrough) for r in p_reps),
                        "repaired_literal_items": sum(int(bool(r.repaired_literal_units)) for r in p_reps),
                        "repaired_prohibition_items": sum(int(bool(r.repaired_prohibition_units)) for r in p_reps),
                        "repaired_deictic_items": sum(int(bool(r.repaired_deictic_units)) for r in p_reps),
                        "model": "Qwen/Qwen3.5-4B",
                    },
                }
                print(f"  [A3_4B] done in {gens['A3_QWEN35_4B']['meta']['elapsed_s']}s | ok={pok} fb={gens['A3_QWEN35_4B']['meta']['fallbacks']} pt={gens['A3_QWEN35_4B']['meta']['passthroughs']}", flush=True)
                _save_gens()
        finally:
            del tok, model
            _free_vram()

    # EXP-008: Qwen/Qwen4-35B-A3B (UD-IQ4_XS 4-bit GGUF via llama.cpp b13879 json_schema GBNF)
    if not args.skip_qwen4 and "A3_QWEN4_35B_A3B_4BIT" not in gens:
        gens["A3_QWEN4_35B_A3B_4BIT"] = _run_qwen4_gguf_arm(primary, clean_ctrl, blind_ctx, args.cache_dir)
        _save_gens()

    # EXP-006 + Puerta 1.2 Contexto Ciego simetrico + EXP-009 Determinismo: Qwen3.5-9B (bf16)
    ctx_cache = args.cache_dir / "gate1_blind_ctx_v2.json"
    det_cache = args.cache_dir / "gate1_determinism_v2.json"
    if "A3_QWEN35_9B" not in gens or not ctx_cache.exists() or not det_cache.exists():
        tok, model = _load_lm("Qwen/Qwen3.5-9B")
        try:
            if "A3_QWEN35_9B" not in gens:
                t0 = time.time()
                print("[RUN] A3_QWEN35_9B (prefill JSON + skip passthroughs)...", flush=True)
                p_outs, _, p_reps, pi, po, pok = _run_a3_batch(tok, model, primary, batch_size=8)
                c_outs, _, _, ci, co, _ = _run_a3_batch(tok, model, clean_ctrl, batch_size=8)
                gens["A3_QWEN35_9B"] = {
                    "primary": p_outs,
                    "clean_ctrl": c_outs,
                    "meta": {
                        "in_tok": pi + ci,
                        "out_tok": po + co,
                        "elapsed_s": round(time.time() - t0, 1),
                        "parsed_ok": pok,
                        "fallbacks": sum(int(r.fallback_to_raw) for r in p_reps),
                        "passthroughs": sum(int(r.passthrough) for r in p_reps),
                        "repaired_literal_items": sum(int(bool(r.repaired_literal_units)) for r in p_reps),
                        "repaired_prohibition_items": sum(int(bool(r.repaired_prohibition_units)) for r in p_reps),
                        "repaired_deictic_items": sum(int(bool(r.repaired_deictic_units)) for r in p_reps),
                        "model": "Qwen/Qwen3.5-9B",
                    },
                }
                print(f"  [A3_9B] done in {gens['A3_QWEN35_9B']['meta']['elapsed_s']}s | ok={pok} fb={gens['A3_QWEN35_9B']['meta']['fallbacks']} pt={gens['A3_QWEN35_9B']['meta']['passthroughs']}", flush=True)
                _save_gens()

            if not ctx_cache.exists():
                t0 = time.time()
                print(f"[RUN] Puerta 1.2 Contexto Ciego simetrico (n={len(blind_ctx)})...", flush=True)
                blind_free_list = gens.get("A2_FREE_QWEN35_4B", {}).get("blind_free", [x["raw_text"] for x in blind_ctx])
                hints = ["\n".join(f"{m['role']}: {m['text'][:300]}" for m in it["history"][-2:]) for it in blind_ctx]
                p_blinds, _, _, _, _, pb_ok = _run_a3_batch(tok, model, blind_ctx, batch_size=8, preserve_deictics=True)
                p_lights, _, _, _, _, pl_ok = _run_a3_batch(tok, model, blind_ctx, batch_size=8, history_hints=hints, preserve_deictics=True)
                print(f"  [BLIND_CTX_PARSE] blind_a3_ok={pb_ok}, lightctx_a3_ok={pl_ok}", flush=True)

                variants: list[tuple[str, list[str]]] = [
                    ("oracle_gold", [x["gold_rewrite"] for x in blind_ctx]),
                    ("direct_raw", [x["raw_text"] for x in blind_ctx]),
                    ("blind_free", blind_free_list),
                    ("blind_a3_guarded", p_blinds),
                    ("lightctx_a3", p_lights),
                ]
                prompt_map = {
                    "direct_raw": [x["raw_text"] for x in blind_ctx],
                    "blind_free": blind_free_list,
                    "blind_a3_guarded": p_blinds,
                    "lightctx_a3": p_lights,
                }
                if "A3_QWEN4_35B_A3B_4BIT" in gens and len(gens["A3_QWEN4_35B_A3B_4BIT"].get("blind_a3_qwen4_guarded", [])) == len(blind_ctx):
                    q4_blinds = gens["A3_QWEN4_35B_A3B_4BIT"]["blind_a3_qwen4_guarded"]
                    variants.append(("blind_a3_qwen4_guarded", q4_blinds))
                    prompt_map["blind_a3_qwen4_guarded"] = q4_blinds

                all_ans: dict[str, list[str]] = {}
                for vname, vlist in variants:
                    pr_list = [
                        _apply_chat(tok, [{"role": m["role"], "content": m["text"]} for m in blind_ctx[i]["history"]] + [{"role": "user", "content": vlist[i]}])
                        for i in range(len(blind_ctx))
                    ]
                    res = _generate_batch(tok, model, pr_list, max_new_tokens=180, batch_size=8)
                    all_ans[vname] = [_strip_think(r[0]) for r in res]

                ctx_records = [
                    {
                        "id": blind_ctx[i]["id"],
                        "source": blind_ctx[i]["source"],
                        "prompts": {vn: prompt_map[vn][i] for vn in prompt_map},
                        "answers": {vn: all_ans[vn][i] for vn in all_ans},
                    }
                    for i in range(len(blind_ctx))
                ]
                ctx_cache.write_text(json.dumps(ctx_records, ensure_ascii=False), encoding="utf-8")
                print(f"  [BLIND_CTX] done in {round(time.time() - t0, 1)}s", flush=True)

            if not det_cache.exists():
                t0 = time.time()
                print("[RUN] EXP-009 Determinismo (n=30 x R=10, batched)...", flush=True)
                det_sample = [x for x in primary if len(x["raw_text"].split()) >= 25][:30]
                runs_a3: list[tuple[list[str], list[Any]]] = []
                for _ in range(10):
                    c_out, ir_out, _, _, _, _ = _run_a3_batch(tok, model, det_sample, batch_size=10)
                    runs_a3.append((c_out, ir_out))
                eos_a3, csa_a3, eos_free = [], [], []
                for idx in range(len(det_sample)):
                    outs_i = [runs_a3[r][0][idx] for r in range(10)]
                    irs_i = [[u.model_dump() for u in runs_a3[r][1][idx].units] for r in range(10)]
                    eos_a3.append(1.0 if len(set(outs_i)) == 1 else 0.0)
                    pair_f1 = [slot_agreement_f1(irs_i[0], irs_i[k]) for k in range(1, 10)]
                    csa_a3.append(sum(pair_f1) / len(pair_f1))
                runs_f = [
                    [_strip_think(r[0]) for r in _generate_batch(tok, model, [_apply_chat(tok, build_a2_free_prompt(x["raw_text"])) for x in det_sample], max_new_tokens=320, batch_size=10)]
                    for _ in range(3)
                ]
                for idx in range(len(det_sample)):
                    eos_free.append(1.0 if len({runs_f[r][idx] for r in range(3)}) == 1 else 0.0)
                det_cache.write_text(json.dumps({"eos_a3": eos_a3, "csa_a3": csa_a3, "eos_free": eos_free}), encoding="utf-8")
                print(f"  [DETERMINISM] done in {round(time.time() - t0, 1)}s", flush=True)
        finally:
            del tok, model
            _free_vram()

    # EXP-007: Segunda familia (google/gemma-4-E4B-it con fallback a microsoft/Phi-4-mini-instruct; NO Ministral para mantener independencia del gold)
    if not args.skip_gemma and "A3_ALT_FAMILY" not in gens:
        alt_loaded = None
        tok = model = None
        for cand in ("google/gemma-4-E4B-it", "microsoft/Phi-4-mini-instruct"):
            try:
                tok, model = _load_lm(cand)
                alt_loaded = cand
                break
            except Exception as e:
                print(f"[ALT_SKIP] {cand}: {type(e).__name__}: {e}", flush=True)
        if alt_loaded is not None and tok is not None and model is not None:
            try:
                t0 = time.time()
                print(f"[RUN] A3_ALT_FAMILY ({alt_loaded}, prefill JSON + skip passthroughs)...", flush=True)
                p_outs, _, p_reps, pi, po, pok = _run_a3_batch(tok, model, primary, batch_size=8)
                c_outs, _, _, ci, co, _ = _run_a3_batch(tok, model, clean_ctrl, batch_size=8)
                gens["A3_ALT_FAMILY"] = {
                    "primary": p_outs,
                    "clean_ctrl": c_outs,
                    "meta": {
                        "in_tok": pi + ci,
                        "out_tok": po + co,
                        "elapsed_s": round(time.time() - t0, 1),
                        "parsed_ok": pok,
                        "fallbacks": sum(int(r.fallback_to_raw) for r in p_reps),
                        "passthroughs": sum(int(r.passthrough) for r in p_reps),
                        "repaired_literal_items": sum(int(bool(r.repaired_literal_units)) for r in p_reps),
                        "repaired_prohibition_items": sum(int(bool(r.repaired_prohibition_units)) for r in p_reps),
                        "repaired_deictic_items": sum(int(bool(r.repaired_deictic_units)) for r in p_reps),
                        "model": alt_loaded,
                    },
                }
                print(f"  [ALT_FAMILY] done in {gens['A3_ALT_FAMILY']['meta']['elapsed_s']}s | ok={pok} fb={gens['A3_ALT_FAMILY']['meta']['fallbacks']} pt={gens['A3_ALT_FAMILY']['meta']['passthroughs']}", flush=True)
                _save_gens()
            finally:
                del tok, model
                _free_vram()

    return _score_gate1(args, bench, gens)


def _score_gate1(args, bench: dict, gens: dict) -> int:
    primary = bench["primary"]
    clean_ctrl = bench["clean_ctrl"]
    blind_ctx = bench["blind_ctx"]
    ctx_cache = args.cache_dir / "gate1_blind_ctx_v2.json"
    det_cache = args.cache_dir / "gate1_determinism_v2.json"
    # Scoring con Bespoke-MiniCheck-7B en bf16
    print("[EVAL] Loading bespokelabs/Bespoke-MiniCheck-7B (bf16)...", flush=True)
    mc_tok, mc_model = _load_lm("bespokelabs/Bespoke-MiniCheck-7B", trust_remote_code=True)

    arm_order = (
        "A0_RAW",
        "A1_LEXICAL_ONLY",
        "A2_MUESLI_V15",
        "A2_FREE_QWEN35_4B",
        "A3_QWEN35_4B",
        "A3_QWEN35_9B",
        "A3_QWEN4_35B_A3B_4BIT",
        "A3_ALT_FAMILY",
    )
    results: dict[str, Any] = {
        "bench_version": "v2",
        "scope": "exploratory_pilot_only",
        "gold_adjudicator": GOLD_ADJUDICATOR_MODEL,
        "arms": {},
        "blind_ctx": {},
        "determinism": {},
    }
    raw_ril = None
    try:
        # Controles de funcionamiento, ajenos al banco y a las tasas publicadas.
        checks = _score_minicheck_batch(mc_tok, mc_model, [
            ("The train arrived early.", "The train arrived early."),
            ("The train arrived early.", "The train arrived late."),
        ])
        if not (checks[0] > 0.5 and checks[1] <= 0.5):
            raise ValueError("Fallaron los controles de identidad y contradicción del evaluador")
        print("[EVAL] Controles de tokenización, identidad y contradicción superados.", flush=True)
        for arm_name in arm_order:
            if arm_name not in gens:
                continue
            payload = gens[arm_name]
            p_outs = payload["primary"]
            c_outs = payload["clean_ctrl"]

            air_pairs, air_meta = [], []
            ril_pairs = []
            hir_pairs = []
            liec_vals, per_vals = [], []
            for idx, item in enumerate(primary):
                out_txt = p_outs[idx]
                liec, per = _deterministic_liec_and_per(item["raw_text"], out_txt)
                liec_vals.append(liec)
                per_vals.append(per)
                is_private = item["source"] == "private_spoken_corpus"
                for u in item["active_units"]:
                    air_pairs.append((out_txt, u["text"]))
                    air_meta.append((idx, u.get("critical", False), item["lang"], is_private))
                for sup in item.get("superseded_units", []):
                    ril_pairs.append((out_txt, sup))
                for claim in _split_claims(out_txt):
                    hir_pairs.append((item["raw_text"], claim))

            codr_pairs = []
            for idx, item in enumerate(clean_ctrl):
                for u in item["active_units"]:
                    codr_pairs.append((c_outs[idx], u["text"]))

            print(f"[SCORE] {arm_name}: air={len(air_pairs)}, ril={len(ril_pairs)}, hir={len(hir_pairs)}, codr={len(codr_pairs)}", flush=True)
            air_probs = _score_minicheck_batch(mc_tok, mc_model, air_pairs)
            ril_probs = _score_minicheck_batch(mc_tok, mc_model, ril_pairs) if ril_pairs else []
            hir_probs = _score_minicheck_batch(mc_tok, mc_model, hir_pairs) if hir_pairs else []
            codr_probs = _score_minicheck_batch(mc_tok, mc_model, codr_pairs) if codr_pairs else []

            air_bin = [1.0 if p > 0.5 else 0.0 for p in air_probs]
            ccor_bin = [0.0 if p > 0.5 else 1.0 for p, (_, crit, _, _) in zip(air_probs, air_meta) if crit]
            air_en = [1.0 if p > 0.5 else 0.0 for p, (_, _, lg, _) in zip(air_probs, air_meta) if lg == "en"]
            air_es = [1.0 if p > 0.5 else 0.0 for p, (_, _, lg, _) in zip(air_probs, air_meta) if lg == "es"]
            air_pub = [1.0 if p > 0.5 else 0.0 for p, (_, _, _, is_p) in zip(air_probs, air_meta) if not is_p]
            air_priv = [1.0 if p > 0.5 else 0.0 for p, (_, _, _, is_p) in zip(air_probs, air_meta) if is_p]
            ril_bin = [1.0 if p > 0.5 else 0.0 for p in ril_probs]
            hir_bin = [0.0 if p > 0.5 else 1.0 for p in hir_probs]
            codr_bin = [0.0 if p > 0.5 else 1.0 for p in codr_probs]

            air_m, air_lo, air_hi = bootstrap_ci(air_bin)
            ccor_m, ccor_lo, ccor_hi = bootstrap_ci(ccor_bin) if ccor_bin else (0.0, 0.0, 0.0)
            ril_m, ril_lo, ril_hi = bootstrap_ci(ril_bin) if ril_bin else (0.0, 0.0, 0.0)
            hir_m, hir_lo, hir_hi = bootstrap_ci(hir_bin) if hir_bin else (0.0, 0.0, 0.0)
            codr_m, codr_lo, codr_hi = bootstrap_ci(codr_bin) if codr_bin else (0.0, 0.0, 0.0)
            liec_m = sum(liec_vals) / max(1, len(liec_vals))
            per_m = sum(per_vals) / max(1, len(per_vals))

            if arm_name == "A0_RAW":
                raw_ril = ril_m
            # El protocolo exige RIL estrictamente menor que en bruto.
            # Este control parcial no sustituye al dictamen de Puerta 1.
            p1_fid_pass = (
                raw_ril is not None and ril_m < raw_ril
                and all((air_bin, ccor_bin, ril_bin, hir_bin, codr_bin))
                and air_m >= 0.98
                and air_lo >= 0.965
                and ccor_m <= 0.005
                and per_m == 0.0
                and ril_m <= 0.02
                and hir_m <= 0.01
                and liec_m == 1.0
                and codr_m <= 0.01
            )
            results["arms"][arm_name] = {
                "meta": payload.get("meta", {}),
                "AIR": {"mean": round(air_m, 4), "ci_low": round(air_lo, 4), "ci_high": round(air_hi, 4)},
                "AIR_PUBLIC_GOLD": round(sum(air_pub) / max(1, len(air_pub)), 4),
                "AIR_PRIVATE_GOLD": round(sum(air_priv) / max(1, len(air_priv)), 4),
                "AIR_EN": round(sum(air_en) / max(1, len(air_en)), 4),
                "AIR_ES": round(sum(air_es) / max(1, len(air_es)), 4),
                "CCOR": {"mean": round(ccor_m, 4), "ci_low": round(ccor_lo, 4), "ci_high": round(ccor_hi, 4)},
                "PER": round(per_m, 4),
                "RIL": {"mean": round(ril_m, 4), "ci_low": round(ril_lo, 4), "ci_high": round(ril_hi, 4)},
                "HIR": {"mean": round(hir_m, 4), "ci_low": round(hir_lo, 4), "ci_high": round(hir_hi, 4)},
                "LIEC": round(liec_m, 4),
                "CODR": {"mean": round(codr_m, 4), "ci_low": round(codr_lo, 4), "ci_high": round(codr_hi, 4)},
                "n_counts": {"air": len(air_pairs), "ccor": len(ccor_bin), "ril": len(ril_pairs), "hir": len(hir_pairs), "codr": len(codr_pairs)},
                "gate1_fidelity_pass": p1_fid_pass,
            }

        # Evaluacion simetrica Puerta 1.2 Contexto Ciego frente a oracle_gold
        ctx_records = json.loads(ctx_cache.read_text(encoding="utf-8"))
        eval_variants = [vn for vn in ("direct_raw", "blind_free", "blind_a3_guarded", "blind_a3_qwen4_guarded", "lightctx_a3") if vn in ctx_records[0]["prompts"]]
        ctx_stats: dict[str, Any] = {}
        rra_vecs: dict[str, list[float]] = {}
        for vname in eval_variants:
            dcr_vals = [_deterministic_dcr(blind_ctx[i]["raw_text"], ctx_records[i]["prompts"][vname]) for i in range(len(ctx_records))]
            pairs = [
                (ctx_records[i]["answers"][vname], _first_two_sentences(ctx_records[i]["answers"]["oracle_gold"]))
                for i in range(len(ctx_records))
            ]
            probs = _score_minicheck_batch(mc_tok, mc_model, pairs)
            rra_bin = [1.0 if p > 0.5 else 0.0 for p in probs]
            rra_vecs[vname] = rra_bin
            m, lo, hi = bootstrap_ci(rra_bin)
            ctx_stats[vname] = {
                "RRA": {"mean": round(m, 4), "ci_low": round(lo, 4), "ci_high": round(hi, 4)},
                "DCR": round(sum(dcr_vals) / max(1, len(dcr_vals)), 4),
            }

        comp_names = [vn for vn in eval_variants if vn != "direct_raw"]
        pvals = []
        for vname in comp_names:
            b = sum(1 for r, v in zip(rra_vecs["direct_raw"], rra_vecs[vname]) if r == 1.0 and v == 0.0)
            c = sum(1 for r, v in zip(rra_vecs["direct_raw"], rra_vecs[vname]) if r == 0.0 and v == 1.0)
            pvals.append(exact_mcnemar_pvalue(b, c))
            ctx_stats[vname]["delta_vs_raw_pp"] = round((ctx_stats[vname]["RRA"]["mean"] - ctx_stats["direct_raw"]["RRA"]["mean"]) * 100.0, 2)
        adjs = holm_bonferroni(pvals)
        for vname, padj in zip(comp_names, adjs):
            ctx_stats[vname]["p_value_holm"] = round(padj, 4)

        ctx_stats["metric_basis"] = "symmetric_oracle_gold_entailment"
        ctx_stats["n_total"] = len(blind_ctx)
        ctx_stats["n_canard"] = sum(1 for x in blind_ctx if x["source"] == "canard")
        ctx_stats["n_private_recovered"] = sum(1 for x in blind_ctx if x["source"] == "private_recovered_ctx")
        ctx_stats["n_multichallenge"] = sum(1 for x in blind_ctx if x["source"] == "multichallenge")
        results["blind_ctx"] = ctx_stats
        if "blind_a3_qwen4_guarded" in rra_vecs:
            from src.eval.pilot_context_counts import count_paired

            binary = {name: [int(x) for x in vec] for name, vec in rra_vecs.items()}
            results["context_paired_counts"] = count_paired(ctx_records, binary, ctx_stats)

        det = json.loads(det_cache.read_text(encoding="utf-8"))
        results["determinism"] = {
            "n_items": len(det["eos_a3"]),
            "R": 10,
            "A3_EOS": round(sum(det["eos_a3"]) / max(1, len(det["eos_a3"])), 4),
            "A3_CSA": round(sum(det["csa_a3"]) / max(1, len(det["csa_a3"])), 4),
            "A2_FREE_EOS_R3": round(sum(det["eos_free"]) / max(1, len(det["eos_free"])), 4),
        }
    finally:
        del mc_tok, mc_model
        _free_vram()

    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[DONE] Aggregate Gate 1 results written to", args.output_json, flush=True)
    print(json.dumps(results, indent=2, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
