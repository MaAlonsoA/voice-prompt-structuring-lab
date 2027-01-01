"""Esquema SemanticIR (ADR-002) y guardrails deterministas de Puerta 1."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from .invariants import (
    extract_invariants,
    has_filler_cue,
    has_self_repair_cue,
    literal_present,
    normalize_for_match,
    prohibition_label_present,
)
from .segmenter import Clause

SpeechAct = Literal["TASK_EXECUTION", "ANALYTICAL_IDEATION", "FOLLOWUP_EDIT", "MIXED"]
UnitStatus = Literal["ACTIVE", "SUPERSEDED", "FILLER"]
SlotType = Literal[
    "GOAL",
    "SUBTASK",
    "IDEA",
    "HYPOTHESIS",
    "ARGUMENT_EVIDENCE",
    "CONTEXT",
    "HARD_CONSTRAINT",
    "PROHIBITION_PERMISSION",
    "OPEN_QUESTION",
]

_VALID_SPEECH_ACTS = {"TASK_EXECUTION", "ANALYTICAL_IDEATION", "FOLLOWUP_EDIT", "MIXED"}

_STATUS_ALIASES = {
    "ACTIVE": "ACTIVE",
    "ACTIVO": "ACTIVE",
    "ACTIVA": "ACTIVE",
    "VIGENTE": "ACTIVE",
    "KEEP": "ACTIVE",
    "SUPERSEDED": "SUPERSEDED",
    "RETRACTED": "SUPERSEDED",
    "DISCARDED": "SUPERSEDED",
    "DESCARTADO": "SUPERSEDED",
    "DESCARTADA": "SUPERSEDED",
    "REPLACED": "SUPERSEDED",
    "RECTIFICADO": "SUPERSEDED",
    "RECTIFICADA": "SUPERSEDED",
    "CANCELLED": "SUPERSEDED",
    "CANCELED": "SUPERSEDED",
    "OBSOLETE": "SUPERSEDED",
    "FILLER": "FILLER",
    "MULETILLA": "FILLER",
    "NOISE": "FILLER",
    "RUIDO": "FILLER",
    "DISFLUENCY": "FILLER",
}

_SLOT_ALIASES = {
    "GOAL": "GOAL",
    "OBJETIVO": "GOAL",
    "META": "GOAL",
    "MAIN_GOAL": "GOAL",
    "SUBTASK": "SUBTASK",
    "SUBTAREA": "SUBTASK",
    "TAREA": "SUBTASK",
    "TASK": "SUBTASK",
    "ACTION": "SUBTASK",
    "STEP": "SUBTASK",
    "PASO": "SUBTASK",
    "IDEA": "IDEA",
    "HYPOTHESIS": "HYPOTHESIS",
    "HIPOTESIS": "HYPOTHESIS",
    "ARGUMENT_EVIDENCE": "ARGUMENT_EVIDENCE",
    "ARGUMENTO_EVIDENCIA": "ARGUMENT_EVIDENCE",
    "ARGUMENTO": "ARGUMENT_EVIDENCE",
    "EVIDENCIA": "ARGUMENT_EVIDENCE",
    "ARGUMENT": "ARGUMENT_EVIDENCE",
    "EVIDENCE": "ARGUMENT_EVIDENCE",
    "CONTEXT": "CONTEXT",
    "CONTEXTO": "CONTEXT",
    "BACKGROUND": "CONTEXT",
    "INFO": "CONTEXT",
    "HARD_CONSTRAINT": "HARD_CONSTRAINT",
    "RESTRICCION": "HARD_CONSTRAINT",
    "CONSTRAINT": "HARD_CONSTRAINT",
    "REQUIREMENT": "HARD_CONSTRAINT",
    "REQUISITO": "HARD_CONSTRAINT",
    "PROHIBITION_PERMISSION": "PROHIBITION_PERMISSION",
    "PROHIBICION_PERMISO": "PROHIBITION_PERMISSION",
    "PROHIBICION": "PROHIBITION_PERMISSION",
    "PERMISO": "PROHIBITION_PERMISSION",
    "PROHIBITION": "PROHIBITION_PERMISSION",
    "PERMISSION": "PROHIBITION_PERMISSION",
    "PERMISSIONS": "PROHIBITION_PERMISSION",
    "OPEN_QUESTION": "OPEN_QUESTION",
    "DUDA_ABIERTA": "OPEN_QUESTION",
    "PREGUNTA": "OPEN_QUESTION",
    "PREGUNTA_ABIERTA": "OPEN_QUESTION",
    "QUESTION": "OPEN_QUESTION",
    "DOUBT": "OPEN_QUESTION",
    "OPEN_DOUBT": "OPEN_QUESTION",
}

_ID_STR_RE = re.compile(r"^\[?[sS]?(\d+)\]?$")


def _norm_enum_key(val: Any) -> str:
    s = str(val).strip()
    s = "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))
    return re.sub(r"[\s\-/]+", "_", s.upper()).strip("_")


def _coerce_int_id(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, (list, tuple)):
        for elem in val:
            parsed = _coerce_int_id(elem)
            if parsed is not None:
                return parsed
        return None
    if isinstance(val, str):
        s = val.strip()
        if not s or s.lower() in ("null", "none", "n/a", "na"):
            return None
        m = _ID_STR_RE.match(s)
        if m:
            return int(m.group(1))
    return None


def _coerce_int_id_list(val: Any) -> Any:
    if val is None:
        return val
    if isinstance(val, (int, str)) and not isinstance(val, bool):
        parsed = _coerce_int_id(val)
        return [parsed] if parsed is not None else []
    if isinstance(val, (list, tuple)):
        out: list[int] = []
        for elem in val:
            parsed = _coerce_int_id(elem)
            if parsed is not None:
                out.append(parsed)
        return out
    return val


class SemanticUnit(BaseModel):
    source_ids: list[int] = Field(..., min_length=1, description="IDs de clausulas [S1..Sn] cubiertas")
    status: UnitStatus = Field(..., description="ACTIVE, SUPERSEDED o FILLER")
    superseded_by: int | None = Field(default=None, description="ID de clausula que rectifica esta unidad")
    slot: SlotType = Field(..., description="Categoria semantica del contenido")
    rel_target: int | None = Field(default=None, description="ID de clausula objetivo (ej. argumento que apoya hipotesis)")
    order_key: int = Field(default=1, description="Orden logico final ascendente")
    clean_text: str = Field(..., description="Texto fiel de la unidad, sin alucinar ni borrar literales/negaciones")

    @model_validator(mode="before")
    @classmethod
    def _normalize_unit(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        d = dict(data)
        if "source_ids" in d:
            d["source_ids"] = _coerce_int_id_list(d["source_ids"])
        if "superseded_by" in d:
            d["superseded_by"] = _coerce_int_id(d["superseded_by"])
        if "rel_target" in d:
            d["rel_target"] = _coerce_int_id(d["rel_target"])
        if "status" in d and d["status"] is not None:
            st_key = _norm_enum_key(d["status"])
            if st_key in _STATUS_ALIASES:
                d["status"] = _STATUS_ALIASES[st_key]
        if "slot" in d and d["slot"] is not None:
            sl_key = _norm_enum_key(d["slot"])
            if sl_key in _SLOT_ALIASES:
                d["slot"] = _SLOT_ALIASES[sl_key]
        if not d.get("clean_text"):
            for alias in ("clean_clause", "text", "statement"):
                if alias in d and d[alias] is not None and str(d[alias]).strip():
                    d["clean_text"] = str(d[alias]).strip()
                    break
        if d.get("order_key") is None:
            d["order_key"] = 1
        elif isinstance(d["order_key"], str) and d["order_key"].strip().isdigit():
            d["order_key"] = int(d["order_key"].strip())
        return d


class SemanticIR(BaseModel):
    speech_act: SpeechAct = Field(..., description="Tipo global del dictado")
    units: list[SemanticUnit] = Field(..., min_length=1)

    @model_validator(mode="before")
    @classmethod
    def _normalize_ir(cls, data: Any) -> Any:
        if isinstance(data, list):
            data = {"speech_act": "TASK_EXECUTION", "units": data}
        if not isinstance(data, dict):
            return data
        d = dict(data)
        if "speech_act" not in d and "speech_act_global" in d:
            d["speech_act"] = d["speech_act_global"]
        sa_raw = d.get("speech_act")
        if sa_raw is None:
            d["speech_act"] = "TASK_EXECUTION"
        else:
            sa_key = _norm_enum_key(sa_raw)
            if sa_key == "FOLLOW_UP_EDIT":
                sa_key = "FOLLOWUP_EDIT"
            d["speech_act"] = sa_key if sa_key in _VALID_SPEECH_ACTS else "TASK_EXECUTION"
        raw_units = d.get("units")
        if isinstance(raw_units, list):
            norm_units: list[Any] = []
            for idx, u in enumerate(raw_units):
                if isinstance(u, dict):
                    uc = dict(u)
                    if uc.get("order_key") is None:
                        uc["order_key"] = idx + 1
                    norm_units.append(uc)
                else:
                    norm_units.append(u)
            d["units"] = norm_units
        return d


def ir_json_schema() -> dict:
    return SemanticIR.model_json_schema()


def flat_ir_json_schema() -> dict:
    """Esquema JSON plano sin $defs/$ref para gramaticas GBNF estrictas (llama.cpp)."""
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["speech_act", "units"],
        "properties": {
            "speech_act": {
                "type": "string",
                "enum": ["TASK_EXECUTION", "ANALYTICAL_IDEATION", "FOLLOWUP_EDIT", "MIXED"],
            },
            "units": {
                "type": "array",
                "minItems": 1,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["source_ids", "status", "superseded_by", "slot", "rel_target", "order_key", "clean_text"],
                    "properties": {
                        "source_ids": {
                            "type": "array",
                            "minItems": 1,
                            "items": {"type": "integer"},
                        },
                        "status": {
                            "type": "string",
                            "enum": ["ACTIVE", "SUPERSEDED", "FILLER"],
                        },
                        "superseded_by": {
                            "anyOf": [{"type": "integer"}, {"type": "null"}],
                        },
                        "slot": {
                            "type": "string",
                            "enum": [
                                "GOAL",
                                "SUBTASK",
                                "IDEA",
                                "HYPOTHESIS",
                                "ARGUMENT_EVIDENCE",
                                "CONTEXT",
                                "HARD_CONSTRAINT",
                                "PROHIBITION_PERMISSION",
                                "OPEN_QUESTION",
                            ],
                        },
                        "rel_target": {
                            "anyOf": [{"type": "integer"}, {"type": "null"}],
                        },
                        "order_key": {"type": "integer"},
                        "clean_text": {"type": "string"},
                    },
                },
            },
        },
    }


@dataclass
class VerificationReport:
    passthrough: bool = False
    fallback_to_raw: bool = False
    recovered_missing_clauses: list[int] = field(default_factory=list)
    repaired_literal_units: list[list[int]] = field(default_factory=list)
    repaired_prohibition_units: list[list[int]] = field(default_factory=list)
    repaired_deictic_units: list[list[int]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def should_passthrough(raw_text: str, clauses: list[Clause], ir: SemanticIR | None = None) -> bool:
    """Invariante FND-004: dictados cortos/limpios pasan intactos sin cabeceras artificiales."""
    words = raw_text.split()
    if len(words) < 22 and not has_self_repair_cue(raw_text) and not has_filler_cue(raw_text):
        return True
    if ir is not None and len(clauses) == 1:
        active_units = [u for u in ir.units if u.status == "ACTIVE"]
        if len(active_units) == 1 and not has_self_repair_cue(raw_text) and not has_filler_cue(raw_text):
            return True
    return False


_should_passthrough = should_passthrough


def verify_and_repair_ir(
    raw_text: str,
    clauses: list[Clause],
    ir: SemanticIR | None,
    *,
    preserve_deictics: bool = True,
    allow_passthrough: bool = True,
) -> tuple[SemanticIR, VerificationReport]:
    """Aplica los guardrails bloqueantes de Puerta 1 sobre SemanticIR.

    Invariantes garantizados:
    1. Cobertura completa: toda clausula 1..n aparece en source_ids.
    2. LIEC=100% y PER=0%: ningun literal tecnico ni marcador de prohibicion/solo-lectura
       de una clausula ACTIVE se pierde (se restaura la clausula literal si el extractor fallo).
    3. Preservacion deictica: en modo ciego se conservan las anclas deicticas literales.
    4. Fallback seguro a A0_RAW si el IR es nulo/corrupto.
    """
    report = VerificationReport()
    clause_map = {c.id: c for c in clauses}
    all_ids = set(clause_map.keys())

    if allow_passthrough and _should_passthrough(raw_text, clauses, ir):
        report.passthrough = True
        unit = SemanticUnit(
            source_ids=sorted(all_ids) or [1],
            status="ACTIVE",
            slot="GOAL",
            order_key=1,
            clean_text=raw_text.strip(),
        )
        return SemanticIR(speech_act="FOLLOWUP_EDIT" if extract_invariants(raw_text).deictic_anchors else "TASK_EXECUTION", units=[unit]), report

    if ir is None or not ir.units:
        report.fallback_to_raw = True
        report.notes.append("IR invalido o vacio -> fallback seguro a A0_RAW")
        fallback_units = [
            SemanticUnit(
                source_ids=[c.id],
                status="ACTIVE",
                slot="GOAL" if c.id == 1 else "CONTEXT",
                order_key=c.id,
                clean_text=c.text,
            )
            for c in clauses
        ] or [
            SemanticUnit(source_ids=[1], status="ACTIVE", slot="GOAL", order_key=1, clean_text=raw_text.strip())
        ]
        return SemanticIR(speech_act="TASK_EXECUTION", units=fallback_units), report

    units = [u.model_copy(deep=True) for u in ir.units]

    # 1. Filtrar source_ids invalidos y detectar clausulas faltantes
    covered: set[int] = set()
    cleaned_units: list[SemanticUnit] = []
    for u in units:
        valid_ids = [sid for sid in u.source_ids if sid in all_ids]
        if not valid_ids:
            continue
        u.source_ids = valid_ids
        covered.update(valid_ids)
        cleaned_units.append(u)

    missing_ids = sorted(all_ids - covered)
    for mid in missing_ids:
        c = clause_map[mid]
        cleaned_units.append(
            SemanticUnit(
                source_ids=[mid],
                status="ACTIVE",
                slot="PROHIBITION_PERMISSION" if extract_invariants(c.text).prohibition_cues else "CONTEXT",
                order_key=mid * 10,
                clean_text=c.text,
            )
        )
        report.recovered_missing_clauses.append(mid)

    # 2. Proteccion anti-borrado indebido de clausulas marcadas FILLER con literales o negaciones
    for u in cleaned_units:
        src_joined = " ".join(clause_map[sid].text for sid in u.source_ids)
        src_inv = extract_invariants(src_joined)
        if u.status == "FILLER" and (src_inv.literals or src_inv.prohibition_cues or len(src_joined.split()) >= 8):
            u.status = "ACTIVE"
            u.clean_text = src_joined
            u.slot = "PROHIBITION_PERMISSION" if src_inv.prohibition_cues else "CONTEXT"
            report.notes.append(f"Clausula {u.source_ids} rescatada de FILLER (contenía info relevante)")

    # 3. Garantizar LIEC=100%, PER=0% y preservacion deictica en unidades ACTIVE
    for u in cleaned_units:
        if u.status != "ACTIVE":
            continue
        src_joined = " ".join(clause_map[sid].text for sid in u.source_ids)
        if not u.clean_text or not u.clean_text.strip():
            u.clean_text = src_joined
        src_inv = extract_invariants(src_joined)

        missing_lits = [lit for lit in src_inv.literals if not literal_present(lit, u.clean_text)]
        if missing_lits:
            u.clean_text = src_joined
            report.repaired_literal_units.append(list(u.source_ids))

        missing_prohs = [pl for pl in src_inv.prohibition_cues if not prohibition_label_present(pl, u.clean_text)]
        if missing_prohs:
            u.clean_text = src_joined
            u.slot = "PROHIBITION_PERMISSION"
            report.repaired_prohibition_units.append(list(u.source_ids))

        if preserve_deictics and src_inv.deictic_anchors:
            clean_norm = normalize_for_match(u.clean_text)
            missing_deix = [d for d in src_inv.deictic_anchors if normalize_for_match(d) not in clean_norm]
            if missing_deix:
                u.clean_text = src_joined
                report.repaired_deictic_units.append(list(u.source_ids))

    # 4. Evitar vaciar completamente un dictado si el modelo marco todo como SUPERSEDED/FILLER
    if not any(u.status == "ACTIVE" for u in cleaned_units):
        report.fallback_to_raw = True
        report.notes.append("Ninguna unidad quedo ACTIVE -> fallback seguro a A0_RAW")
        fallback_units = [
            SemanticUnit(source_ids=[c.id], status="ACTIVE", slot="GOAL" if c.id == 1 else "CONTEXT", order_key=c.id, clean_text=c.text)
            for c in clauses
        ]
        return SemanticIR(speech_act=ir.speech_act, units=fallback_units), report

    return SemanticIR(speech_act=ir.speech_act, units=cleaned_units), report
