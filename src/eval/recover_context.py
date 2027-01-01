"""Recuperacion local de contexto conversacional previo (solo lectura, sin rutas hardcodeadas)."""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
from typing import Any


def _norm_tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9áéíóúüñ]+", text.lower())


def _extract_msg_text(obj: dict[str, Any]) -> tuple[str | None, str]:
    """Extrae (role, text) desde formatos comunes de logs JSONL de agentes."""
    # Formato Claude / mensajes directos
    msg = obj.get("message") if isinstance(obj.get("message"), dict) else None
    if msg:
        role = msg.get("role")
        content = msg.get("content", "")
        if isinstance(content, str):
            return role, content
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    parts.append(str(item.get("text", "")))
            return role, "\n".join(parts)

    # Formato Codex response_item
    payload = obj.get("payload") if isinstance(obj.get("payload"), dict) else None
    if payload and payload.get("type") == "message":
        role = payload.get("role")
        content = payload.get("content", [])
        if isinstance(content, str):
            return role, content
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict) and item.get("type") in ("input_text", "output_text", "text"):
                    parts.append(str(item.get("text", "")))
            return role, "\n".join(parts)

    # Formato generico
    if isinstance(obj.get("role"), str) and isinstance(obj.get("text"), str):
        return obj["role"], obj["text"]
    return None, ""


def load_session_turns(
    roots: list[pathlib.Path],
    since_iso: str,
    exclude_substrings: tuple[str, ...],
) -> list[dict[str, Any]]:
    cutoff = datetime.datetime.fromisoformat(since_iso).timestamp()
    sessions: list[dict[str, Any]] = []
    excl_low = tuple(s.lower() for s in exclude_substrings if s)

    for root in roots:
        if not root.exists():
            continue
        for fp in root.rglob("*.jsonl"):
            fp_low = str(fp).lower()
            if any(bad in fp_low for bad in excl_low):
                continue
            try:
                if fp.stat().st_mtime < cutoff:
                    continue
                raw_lines = fp.read_text(encoding="utf-8", errors="ignore").splitlines()
            except Exception:
                continue
            turns: list[tuple[str, str]] = []
            skip_file = False
            for line in raw_lines:
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                role, text = _extract_msg_text(obj)
                if role in ("user", "assistant") and text.strip():
                    t_low = text.lower()
                    if any(bad in t_low for bad in excl_low):
                        skip_file = True
                        break
                    turns.append((role, text.strip()))
            if not skip_file and turns:
                sessions.append({"file": str(fp), "turns": turns})
    return sessions


def match_dictations_to_history(
    dictations: list[dict[str, Any]],
    sessions: list[dict[str, Any]],
    *,
    min_words: int = 8,
    max_prev_turns: int = 3,
    min_containment: float = 0.78,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    # Pre-indexar mensajes de usuario de cada sesion
    indexed_msgs: list[dict[str, Any]] = []
    for s_idx, sess in enumerate(sessions):
        turns = sess["turns"]
        for t_idx, (role, text) in enumerate(turns):
            if role != "user":
                continue
            toks = _norm_tokens(text)
            if len(toks) < min_words:
                continue
            prev_turns = []
            for p_role, p_text in turns[max(0, t_idx - max_prev_turns) : t_idx]:
                prev_turns.append({"role": p_role, "text": p_text[:2000]})
            indexed_msgs.append(
                {
                    "session_idx": s_idx,
                    "turn_idx": t_idx,
                    "text_norm": " ".join(toks),
                    "tok_set": set(toks),
                    "prev_turns": prev_turns,
                }
            )

    matched: list[dict[str, Any]] = []
    matched_with_history = 0
    matched_exact = 0
    eligible = 0

    for idx, d in enumerate(dictations):
        raw = str(d.get("raw_text", "")).strip()
        toks = _norm_tokens(raw)
        if len(toks) < min_words:
            continue
        eligible += 1
        d_norm = " ".join(toks)
        d_set = set(toks)
        probe = " ".join(toks[:10])

        best_msg = None
        best_score = 0.0
        best_kind = ""
        for msg in indexed_msgs:
            if len(probe) >= 24 and probe in msg["text_norm"]:
                best_msg = msg
                best_score = 1.0
                best_kind = "exact_prefix"
                break
            overlap = len(d_set & msg["tok_set"]) / max(1, len(d_set))
            if overlap >= min_containment and overlap > best_score:
                best_msg = msg
                best_score = overlap
                best_kind = "token_containment"

        if best_msg is not None:
            if best_kind == "exact_prefix":
                matched_exact += 1
            if best_msg["prev_turns"]:
                matched_with_history += 1
                matched.append(
                    {
                        "opaque_id": f"REC_{len(matched)+1:03d}",
                        "source_dict_id": d.get("id", idx),
                        "match_kind": best_kind,
                        "match_score": round(best_score, 4),
                        "turn_index": best_msg["turn_idx"],
                        "history": best_msg["prev_turns"],
                        "raw_text": raw,
                    }
                )

    stats = {
        "total_dictations": len(dictations),
        "eligible_ge_min_words": eligible,
        "sessions_scanned": len(sessions),
        "user_messages_indexed": len(indexed_msgs),
        "matched_exact_prefix": matched_exact,
        "matched_with_history": matched_with_history,
        "recovery_rate_with_history": round(matched_with_history / max(1, eligible), 4),
    }
    return matched, stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Recupera historial real previo para dictados locales.")
    parser.add_argument("--raw-jsonl", required=True, type=pathlib.Path)
    parser.add_argument("--session-root", action="append", required=True, type=pathlib.Path)
    parser.add_argument("--since", default="2026-12-28T00:00:00")
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("--output-jsonl", required=True, type=pathlib.Path)
    parser.add_argument("--min-words", type=int, default=8)
    args = parser.parse_args()

    dictations = [
        json.loads(line)
        for line in args.raw_jsonl.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    sessions = load_session_turns(args.session_root, args.since, tuple(args.exclude))
    matched, stats = match_dictations_to_history(dictations, sessions, min_words=args.min_words)

    args.output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with args.output_jsonl.open("w", encoding="utf-8") as fh:
        for row in matched:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(json.dumps(stats, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
