"""Segmentador determinista en clausulas [S1]..[Sn] protegiendo tokens tecnicos."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Clause:
    id: int
    text: str
    char_start: int
    char_end: int


# Protege codigo inline, URLs, rutas y numeros decimales antes de dividir en fronteras.
_PROTECT_RE = re.compile(
    r"`[^`]+`|https?://[^\s,;)>\]]+|(?:\.{0,2}/)?[\w.\-]+/[\w.\-/]+|\b\d+[.,]\d+\b|--[a-zA-Z][\w\-]*"
)

# Fronteras de clausula: saltos de linea, puntuacion fuerte o marcadores de giro/rectificacion.
_BOUNDARY_RE = re.compile(
    r"(?:\n+|(?<=[.!?;:])\s+|,\s+(?=(?:o\s+sea|mejor\s+dicho|no,?\s+espera|espera|perd[oó]n|en\s+realidad|quiero\s+decir|pero\s+no|sin\s+embargo|adem[aá]s|por\s+otro\s+lado|otra\s+cosa|luego|despu[eé]s|y\s+finalmente|finalmente|scratch\s+that|wait,?\s+no|i\s+mean|actually|however|also|then|finally)\b))",
    re.I,
)

# Corte adicional antes de marcadores fuertes de autorrectificacion incluso sin coma.
_REPAIR_SPLIT_RE = re.compile(
    r"\s+(?=(?:no,?\s+espera\b|mejor\s+dicho\b|scratch\s+that\b|wait,?\s+no\b|actually,?\s+make\s+that\b))",
    re.I,
)


def segment_into_clauses(text: str, max_clause_words: int = 45) -> list[Clause]:
    """Divide text en clausulas numeradas [S1..Sn] preservando spans exactos."""
    if not text or not text.strip():
        return []

    placeholders: dict[str, str] = {}

    def _mask(match: re.Match[str]) -> str:
        key = f"__PROT_{len(placeholders)}__"
        placeholders[key] = match.group(0)
        return key

    masked = _PROTECT_RE.sub(_mask, text)

    def _unmask(s: str) -> str:
        for k, v in placeholders.items():
            s = s.replace(k, v)
        return s

    # Primero dividir por fronteras fuertes
    raw_parts = [p.strip() for p in _BOUNDARY_RE.split(masked) if p and p.strip()]
    # Luego separar giros explicitos de autorrectificacion sin coma
    parts: list[str] = []
    for p in raw_parts:
        sub = [sp.strip() for sp in _REPAIR_SPLIT_RE.split(p) if sp and sp.strip()]
        parts.extend(sub)

    # Si alguna clausula queda muy larga (>max_clause_words), partir por comas suaves
    refined: list[str] = []
    for p in parts:
        if len(p.split()) > max_clause_words and "," in p:
            chunks = [c.strip() for c in p.split(",") if c.strip()]
            buf: list[str] = []
            buf_w = 0
            for ch in chunks:
                cw = len(ch.split())
                if buf and buf_w + cw > max_clause_words:
                    refined.append(", ".join(buf))
                    buf = [ch]
                    buf_w = cw
                else:
                    buf.append(ch)
                    buf_w += cw
            if buf:
                refined.append(", ".join(buf))
        else:
            refined.append(p)

    # Reconstruir texto y calcular char offsets aproximados de forma determinista
    clauses: list[Clause] = []
    cursor = 0
    for idx, part in enumerate(refined, start=1):
        restored = _unmask(part).strip()
        if not restored:
            continue
        pos = text.find(restored, cursor)
        if pos == -1:
            # Fallback por primer token no vacio si hubo normalizacion de espacios
            first_tok = restored.split()[0]
            pos = text.find(first_tok, cursor)
            if pos == -1:
                pos = cursor
        end = min(len(text), pos + len(restored))
        cursor = max(cursor, end)
        clauses.append(Clause(id=idx, text=restored, char_start=pos, char_end=end))

    # Renumerar contiguo desde 1
    return [Clause(id=i, text=c.text, char_start=c.char_start, char_end=c.char_end) for i, c in enumerate(clauses, start=1)]


def format_clauses_for_prompt(clauses: list[Clause]) -> str:
    return "\n".join(f"[S{c.id}] {c.text}" for c in clauses)
