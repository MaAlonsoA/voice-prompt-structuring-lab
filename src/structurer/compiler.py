"""Compilador determinista multi-formato (F1..F4, ADR-002) desde un SemanticIR validado."""
from __future__ import annotations

from collections import defaultdict
from html import escape
from typing import Literal

from .schema import SemanticIR, SemanticUnit, VerificationReport

FormatId = Literal["F1_CLEAN_PROSE", "F2_TYPED_MARKDOWN", "F3_XML_SEMANTIC", "F4_COMPACT_SPEC"]

_SLOT_ORDER = [
    "GOAL",
    "CONTEXT",
    "IDEA",
    "HYPOTHESIS",
    "ARGUMENT_EVIDENCE",
    "SUBTASK",
    "HARD_CONSTRAINT",
    "PROHIBITION_PERMISSION",
    "OPEN_QUESTION",
]

_MD_HEADERS = {
    "GOAL": "Objetivo",
    "CONTEXT": "Contexto",
    "IDEA": "Idea",
    "HYPOTHESIS": "Hipótesis",
    "ARGUMENT_EVIDENCE": "Argumento / Evidencia",
    "SUBTASK": "Subtarea",
    "HARD_CONSTRAINT": "Restricciones",
    "PROHIBITION_PERMISSION": "Prohibiciones y permisos",
    "OPEN_QUESTION": "Preguntas abiertas",
}

_NUMBERED_SLOTS = {"IDEA", "HYPOTHESIS", "ARGUMENT_EVIDENCE", "SUBTASK"}

_XML_TAGS = {
    "GOAL": "goal",
    "CONTEXT": "context",
    "IDEA": "idea",
    "HYPOTHESIS": "hypothesis",
    "ARGUMENT_EVIDENCE": "argument",
    "SUBTASK": "subtask",
    "HARD_CONSTRAINT": "constraint",
    "PROHIBITION_PERMISSION": "prohibition",
    "OPEN_QUESTION": "open_question",
}

_COMPACT_TAGS = {
    "GOAL": "OBJ",
    "CONTEXT": "CTX",
    "IDEA": "IDEA",
    "HYPOTHESIS": "HIP",
    "ARGUMENT_EVIDENCE": "ARG",
    "SUBTASK": "TAREA",
    "HARD_CONSTRAINT": "RESTR",
    "PROHIBITION_PERMISSION": "NO",
    "OPEN_QUESTION": "DUDA",
}


def _active_sorted(ir: SemanticIR) -> list[SemanticUnit]:
    return sorted(
        (u for u in ir.units if u.status == "ACTIVE" and u.clean_text.strip()),
        key=lambda u: (u.order_key, u.source_ids[0]),
    )


def _group_by_slot(active: list[SemanticUnit]) -> dict[str, list[SemanticUnit]]:
    groups: dict[str, list[SemanticUnit]] = defaultdict(list)
    for u in active:
        groups[u.slot].append(u)
    return groups


def _ensure_punct(text: str) -> str:
    t = text.strip()
    if t and t[-1] not in ".!?:;":
        return t + "."
    return t


def compile_ir(
    ir: SemanticIR,
    fmt: FormatId = "F2_TYPED_MARKDOWN",
    report: VerificationReport | None = None,
    raw_text: str | None = None,
) -> str:
    """Compila el mismo SemanticIR en F1, F2, F3 o F4 sin re-invocar ningun LLM."""
    if report is not None and (report.passthrough or report.fallback_to_raw) and raw_text is not None:
        return raw_text.strip()

    active = _active_sorted(ir)
    if not active:
        return (raw_text or "").strip()

    if fmt == "F1_CLEAN_PROSE":
        return " ".join(_ensure_punct(u.clean_text) for u in active)

    groups = _group_by_slot(active)

    if fmt == "F2_TYPED_MARKDOWN":
        lines: list[str] = []
        for slot in _SLOT_ORDER:
            items = groups.get(slot)
            if not items:
                continue
            if slot in _NUMBERED_SLOTS:
                label = _MD_HEADERS[slot]
                for idx, u in enumerate(items, start=1):
                    lines.append(f"## {label} {idx}\n{_ensure_punct(u.clean_text)}")
            else:
                header = _MD_HEADERS[slot]
                if len(items) == 1:
                    lines.append(f"## {header}\n{_ensure_punct(items[0].clean_text)}")
                else:
                    bullets = "\n".join(f"- {_ensure_punct(u.clean_text)}" for u in items)
                    lines.append(f"## {header}\n{bullets}")
        return "\n\n".join(lines)

    if fmt == "F3_XML_SEMANTIC":
        blocks: list[str] = [f'<prompt type="{ir.speech_act}">']
        for slot in _SLOT_ORDER:
            items = groups.get(slot)
            if not items:
                continue
            tag = _XML_TAGS[slot]
            for idx, u in enumerate(items, start=1):
                attrs = f' id="{idx}"' if slot in _NUMBERED_SLOTS else ""
                if u.rel_target is not None:
                    attrs += f' ref="S{u.rel_target}"'
                blocks.append(f"  <{tag}{attrs}>{escape(_ensure_punct(u.clean_text))}</{tag}>")
        blocks.append("</prompt>")
        return "\n".join(blocks)

    if fmt == "F4_COMPACT_SPEC":
        lines = []
        for slot in _SLOT_ORDER:
            items = groups.get(slot)
            if not items:
                continue
            prefix = _COMPACT_TAGS[slot]
            for idx, u in enumerate(items, start=1):
                tag = f"[{prefix}-{idx}]" if slot in _NUMBERED_SLOTS else f"[{prefix}]"
                if u.rel_target is not None:
                    tag = f"[{prefix}-{idx}->S{u.rel_target}]"
                lines.append(f"{tag} {_ensure_punct(u.clean_text)}")
        return "\n".join(lines)

    raise ValueError(f"Formato desconocido: {fmt}")
