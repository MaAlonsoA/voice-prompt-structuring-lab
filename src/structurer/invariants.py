"""Extraccion determinista de invariantes (literales, prohibiciones/permisos y deixis)."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field


def normalize_for_match(text: str) -> str:
    """Minusculas sin acentos, conservando numeros, guiones y barras."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", stripped.lower()).strip()


# Literales tecnicos: codigo inline, URLs, rutas, flags CLI, identificadores tecnicos, numeros/porcentajes/versiones.
_CODE_SPAN_RE = re.compile(r"`([^`]+)`")
_URL_RE = re.compile(r"https?://[^\s,;)>\]]+")
_PATH_RE = re.compile(r"(?:(?<![\w/])\.{0,2}/[\w.\-/]+|(?<![\w/])[\w.\-]+/[\w.\-/]+)")
_FILENAME_RE = re.compile(
    r"\b[\w.\-]+\.(?:py|js|ts|tsx|jsx|json|jsonl|yaml|yml|toml|md|csv|txt|sql|sh|html|css|db|log|env)\b",
    re.I,
)
_FLAG_RE = re.compile(r"(?<!\w)--[a-zA-Z][\w\-]*")
_SNAKE_OR_CAMEL_RE = re.compile(
    r"\b(?:[a-zA-Z]+_[a-zA-Z0-9_]+|[a-z]+[A-Z][a-zA-Z0-9]*|[A-Z]{2,}[0-9]+|[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]+)+)\b"
)
_NUM_UNIT_RE = re.compile(
    r"(?<!\w)(?:v\d+(?:\.\d+)*|\d+(?:[.,]\d+)?%|\d+(?:[.,]\d+)+\b|\d+\b)"
)

PROHIBITION_PATTERNS = [
    ("no_modifiques", re.compile(r"\bno\s+(?:me\s+)?(?:modifiques|toques|cambies|edites|borres|elimines)\b", re.I)),
    ("no_subas", re.compile(r"\bno\s+(?:me\s+)?(?:subas|hagas\s+push|pushees|commitees|publiques)\b", re.I)),
    ("solo_lectura", re.compile(r"\bsolo\s+(?:de\s+)?lectura\b|\bread[- ]only\b", re.I)),
    ("preguntame_antes", re.compile(r"\b(?:preguntame|consultame|avisame|confirmame|pide(?:me)?\s+confirmacion)\s+antes\b|\bask\s+(?:me\s+)?first\b", re.I)),
    ("prohibido", re.compile(r"\b(?:prohibido|queda\s+prohibido|prohibe)\b|\bforbidden\b", re.I)),
    ("nunca_jamas", re.compile(r"\b(?:nunca|jamas|never)\b", re.I)),
    ("sin_neg", re.compile(r"\bsin\s+(?:tocar|modificar|borrar|subir|ejecutar|cambiar|romper|incluir|usar|hacer)\b|\bwithout\s+\w+ing\b", re.I)),
    ("do_not", re.compile(r"\b(?:do\s+not|don'?t|must\s+not|cannot|can'?t)\b", re.I)),
    ("no_clause", re.compile(r"(?:^|[,.;:(\s])no\s+(?=[a-záéíóúüñ]{2,})", re.I)),
]

DEICTIC_RE = re.compile(
    r"\b("
    r"eso|esto|aquello|como\s+antes|lo\s+anterior|lo\s+mismo|"
    r"el\s+otro|la\s+otra|los\s+otros|las\s+otras|"
    r"esa\s+parte|ese\s+archivo|ese\s+fichero|esa\s+carpeta|ese\s+script|"
    r"ese\s+modelo|esa\s+rama|ese\s+error|esa\s+opcion|"
    r"that\s+one|this\s+one|the\s+other\s+one|as\s+before|the\s+previous|same\s+thing|that\s+file"
    r")\b",
    re.I,
)

SELF_REPAIR_RE = re.compile(
    r"\b("
    r"o\s+sea|mejor\s+dicho|no,?\s+espera|espera(?:te)?|perd[oó]n|"
    r"digo\b|bueno\s+no|en\s+realidad|quiero\s+decir|mejor\s+no|"
    r"rectifico|me\s+equivoqu[eé]|olvidalo|olv[ií]date\s+de|"
    r"scratch\s+that|wait,?\s+no|i\s+mean|actually,?\s+no|actually,?\s+make\s+that|sorry,?\s+i\s+mean"
    r")\b",
    re.I,
)

FILLER_RE = re.compile(
    r"\b(eh+|em+|mm+|mmm+|este+|um+|uh+|er+|hmm+)\b",
    re.I,
)


@dataclass
class Invariants:
    literals: list[str] = field(default_factory=list)
    prohibition_cues: list[str] = field(default_factory=list)
    deictic_anchors: list[str] = field(default_factory=list)


def _dedupe_preserve(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for it in items:
        key = normalize_for_match(it)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


def extract_invariants(text: str) -> Invariants:
    """Extrae literales tecnicos, prohibiciones/permisos y anclas deicticas."""
    literals: list[str] = []
    for m in _CODE_SPAN_RE.finditer(text):
        val = m.group(1).strip()
        if val:
            literals.append(val)
    for rx in (_URL_RE, _PATH_RE, _FILENAME_RE, _FLAG_RE, _SNAKE_OR_CAMEL_RE):
        for m in rx.finditer(text):
            val = m.group(0).strip(".,;:)]}>")
            if len(val) >= 2:
                literals.append(val)
    # Numeros: excluir numeros triviales de un digito solo en contexto prose muy comun?
    # No: mantener todos los numeros para conservar cantidades exactas ("5", "40 GB", "100%").
    for m in _NUM_UNIT_RE.finditer(text):
        literals.append(m.group(0).strip())

    prohibitions: list[str] = []
    for label, rx in PROHIBITION_PATTERNS:
        if rx.search(text):
            prohibitions.append(label)

    deictics = [m.group(1) for m in DEICTIC_RE.finditer(text)]

    return Invariants(
        literals=_dedupe_preserve(literals),
        prohibition_cues=prohibitions,
        deictic_anchors=_dedupe_preserve(deictics),
    )


def has_self_repair_cue(text: str) -> bool:
    return bool(SELF_REPAIR_RE.search(text))


def has_filler_cue(text: str) -> bool:
    return bool(FILLER_RE.search(text))


def literal_present(literal: str, target_text: str) -> bool:
    """Comprueba si el literal tecnico aparece en target_text (tolerando backticks/espacios)."""
    lit_low = literal.lower().strip()
    tgt_low = target_text.lower()
    if lit_low in tgt_low:
        return True
    lit_norm = normalize_for_match(literal)
    tgt_norm = normalize_for_match(target_text)
    if lit_norm and lit_norm in tgt_norm:
        return True
    # Permitir separador decimal coma/punto en numeros (3,5 <-> 3.5)
    if re.fullmatch(r"\d+[.,]\d+%?", lit_low):
        alt = lit_low.replace(",", ".") if "," in lit_low else lit_low.replace(".", ",")
        if alt in tgt_low:
            return True
    return False


def prohibition_label_present(label: str, target_text: str) -> bool:
    for name, rx in PROHIBITION_PATTERNS:
        if name == label:
            return bool(rx.search(target_text))
    return False
