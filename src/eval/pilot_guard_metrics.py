"""Indicadores mecánicos originales de Puerta 1. Conservan sus limitaciones conocidas."""
from __future__ import annotations

from src.structurer.invariants import (
    extract_invariants, literal_present, normalize_for_match, prohibition_label_present,
)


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
