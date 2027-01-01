"""Revisión ciega de ADR-012. Las respuestas individuales se quedan fuera del repositorio."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from src.eval.spanish_bank import bank, digest, review_selection


ROOT = Path(__file__).resolve().parents[2]
FORM = ROOT / "docs/revision-ciega-es.html"
START, END = '<script id="pairs" type="application/json">', "</script>"


def materials(groups):
    pairs = []
    for i, k, reverse in review_selection(groups):
        texts = [groups[i][0].text, groups[i][k].text]
        pairs.append(texts[::-1] if reverse else texts)
    return {"series": "ES1-" + digest(pairs)[:10].upper(), "pairs": pairs}


def form_content(content, groups):
    before, start, rest = content.partition(START)
    _, end, after = rest.partition(END)
    if not start or not end or START in after:
        raise ValueError("Marcador de pares ausente o duplicado")
    data = json.dumps(materials(groups), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return before + start + data + end + after


def reference(groups):
    # E equivalentes, D distintos, ? ambiguo. Las claves nunca se incrustan en el HTML.
    return "".join("D" if any(groups[i][k].mask) else "E" for i, k, _ in review_selection(groups))


def parse_code(code, groups):
    series = materials(groups)["series"]
    m = re.fullmatch(re.escape(series) + r"-([ED?]{30})", code.strip().upper())
    if not m:
        raise ValueError("Serie incorrecta o respuestas incompletas")
    return m[1]


def agreement(a, b):
    if not all(re.fullmatch(r"[ED?]{30}", seq) for seq in (a, b)):
        raise ValueError("Se requieren 30 respuestas de la misma serie")
    cells = Counter(x+y for x, y in zip(a, b, strict=True))
    out = {x+y: cells[x+y] for x in "ED?" for y in "ED?"}
    out["unresolved"] = sum(n for k, n in cells.items() if "?" in k)
    out["kappa"] = None
    out["accepted"] = False
    if not out["unresolved"]:
        # Conservar enteros para que la comparación con 0,80 sea exacta.
        n = len(a)
        p = sum(a.count(k)*b.count(k) for k in "ED")
        observed = n * (cells["EE"] + cells["DD"])
        if p < n*n:
            out["kappa"] = (observed-p)/(n*n-p)
            out["accepted"] = 5*(observed-p) >= 4*(n*n-p)
    return out


def score(groups, human, instruments):
    h = parse_code(human, groups)
    gold = reference(groups)
    out = {"human_key": agreement(h, gold)}
    for name in ("reader", "minicheck"):
        if name in instruments:
            out["human_"+name] = agreement(h, parse_code(instruments[name], groups))
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--human", type=Path)
    parser.add_argument("--reader", type=Path)
    parser.add_argument("--minicheck", type=Path)
    args = parser.parse_args()
    groups = bank()
    if args.human:
        files = {k: getattr(args, k) for k in ("reader", "minicheck")}
        report = score(groups, args.human.read_text(), {k:p.read_text() for k,p in files.items() if p})
        print(json.dumps(report, indent=2))
    else:
        before = FORM.read_text(encoding="utf-8")
        after = form_content(before, groups)
        if args.build:
            FORM.write_text(after, encoding="utf-8")
        elif before != after:
            raise SystemExit("El formulario no corresponde al banco registrado")
        print("OK", materials(groups)["series"], "30 pares")
