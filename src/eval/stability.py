"""Indicadores de repetibilidad y perturbación de puntuación de ADR-005.

No se exportan los textos, los identificadores por entrada ni las etiquetas
individuales. Las firmas de comparación solo se usan en el nodo de cálculo.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
import random
import re
from typing import Iterable

from src.eval.metrics import bootstrap_ci, exact_mcnemar_pvalue
from src.structurer.compiler import _active_sorted, _group_by_slot, _SLOT_ORDER
from src.structurer.segmenter import segment_into_clauses

R = 10
SEED = 42
_WORD = re.compile(r"\w+", re.UNICODE)
_PROTECTED = re.compile(
    r"\x60\x60\x60[\s\S]*?\x60\x60\x60|\x60[^\x60]*\x60|https?://\S+|\S*[/\\@_]\S*|--\S+|\S*\d\S*",
    re.IGNORECASE,
)
_BOUNDARY = re.compile(r"(?P<word>[^\W\d_]{4,})(?P<punct>[.,])(?=\s+[^\W\d_]{2,}\b)", re.UNICODE)
_ABBREVIATIONS = frozenset("prof doct dpto dept atta atto avda aprox núms pags págs etcétera trad "
                           "abbr chap incl corp assoc comm misc govt univ approx eejj".split())


def words(text: str) -> tuple[str, ...]:
    return tuple(_WORD.findall(text.casefold()))


def perturb(text: str) -> str | None:
    """Primera coma o punto interior elegible. No toca una cifra ni el contenido técnico."""
    protected = [m.span() for m in _PROTECTED.finditer(text)]
    for m in _BOUNDARY.finditer(text):
        start, i = m.start("word"), m.start("punct")
        if start > 0 and not text[start - 1].isspace():
            continue
        if m["word"].casefold() in _ABBREVIATIONS or m["word"].isupper():
            continue
        if any(a <= i < b or a <= start < b for a, b in protected):
            continue
        if len(words(text[:i])) < 2 or len(words(text[i+1:])) < 2:
            continue
        result = text[:i] + ("," if text[i] == "." else ".") + text[i+1:]
        if words(text) != words(result):
            raise ValueError("La perturbación cambió la secuencia de palabras")
        return result
    return None


def boundaries(text: str) -> tuple[int, ...]:
    """La comparación de cláusulas usa sus longitudes en palabras, no solo el total."""
    return tuple(len(words(c.text)) for c in segment_into_clauses(text))


def signature(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


Slots = tuple[tuple[int, str, str, int], ...]


def slots(ir) -> Slots:
    return tuple(sorted((int(sid), str(u.status), str(u.slot), int(u.order_key))
                        for u in ir.units for sid in u.source_ids))


def f1(a: Slots, b: Slots) -> float:
    # Multiconjunto: las asignaciones duplicadas no desaparecen silenciosamente.
    if not a and not b:
        return 1.0
    return 2 * sum((Counter(a) & Counter(b)).values()) / (len(a) + len(b))


@dataclass(frozen=True)
class Observation:
    exact: str
    lexical: str
    payload: str
    before: Slots | None
    after: Slots | None
    called: bool
    fallback: bool
    passed: bool
    repaired: bool
    truncated: bool
    empty: bool
    same_input: bool


def observation(source: str, final: str, *, raw_ir=None, ir=None, report=None, called=True, truncated=False):
    """El contenido de A3 omite exclusivamente cabeceras introducidas por el compilador."""
    payload = final
    if report is not None and not (report.passthrough or report.fallback_to_raw):
        groups = _group_by_slot(_active_sorted(ir))
        payload = " ".join(u.clean_text for slot in _SLOT_ORDER for u in groups.get(slot, [])) or final
    repair = bool(report and not report.passthrough and not report.fallback_to_raw
                  and raw_ir is not None and ir != raw_ir)
    return Observation(
        signature(final), signature(" ".join(words(final))), signature(" ".join(words(payload))),
        slots(raw_ir) if raw_ir is not None else None, slots(ir) if ir is not None else None,
        called, bool(report and report.fallback_to_raw), bool(report and report.passthrough),
        repair, bool(truncated), not final.strip(), source == final,
    )


def repeat_details(runs: list[list[Observation]], structured: bool) -> list[dict]:
    if len(runs) != R or not runs[0] or len({len(r) for r in runs}) != 1:
        raise ValueError("Se requieren diez corridas completas y alineadas")
    details = []
    rng = random.Random(SEED)
    for entries in zip(*runs):
        if len({x.called for x in entries}) != 1:
            raise ValueError("El filtro previo cambió en entradas idénticas")
        item = {
            "eos": int(len({x.exact for x in entries}) == 1),
            "stable_words": int(len({x.payload for x in entries}) == 1),
            "attempted": int(entries[0].called),
            "calls": sum(x.called for x in entries),
            "unchanged_all": int(all(x.same_input for x in entries)),
            "fallback_any": int(any(x.fallback for x in entries)),
            "fallback_all": int(all(x.fallback for x in entries)),
            "fallback_runs": sum(x.fallback for x in entries),
            "passthrough_runs": sum(x.passed for x in entries),
            "post_call_passthrough_runs": sum(x.passed and x.called for x in entries),
            "repaired_runs": sum(x.repaired for x in entries),
            "truncated_runs": sum(x.truncated for x in entries),
            "empty_runs": sum(x.empty for x in entries),
            "unique_outputs": len({x.exact for x in entries}),
        }
        if structured:
            if any(not x.after for x in entries):
                raise ValueError("Falta la estructura posterior a la verificación")
            pairs = list(combinations(entries, 2))
            rng.shuffle(pairs)
            for attr, key in (("after", "csa"), ("before", "csa_pre")):
                values = []
                for a, b in pairs:
                    x, y = getattr(a, attr), getattr(b, attr)
                    if x is None or y is None:
                        continue
                    if rng.randrange(2):
                        x, y = y, x
                    value = f1(x, y)
                    if value != f1(y, x):
                        raise ValueError("Comparación asimétrica")
                    values.append(value)
                item[key] = sum(values) / len(values) if values else None
                item[key+"_pairs"] = len(values)
                item[key+"_perfect"] = int(bool(values) and min(values) == 1.0)
            item["parsed_runs"] = sum(x.before is not None for x in entries)
            item["valid_all"] = int(item["parsed_runs"] == R)
        details.append(item)
    return details


def interval(xs: list[float]) -> dict:
    if not xs:
        return {}
    estimate, lo, hi = bootstrap_ci(xs, n_boot=10_000, seed=20270101)
    return {"n": len(xs), "mean": round(estimate, 8), "ci_low": round(lo, 8),
            "ci_high": round(hi, 8), "degenerate": int(len(set(xs)) == 1)}


def summarize_repeats(details: list[dict], indices: Iterable[int], *, with_intervals=False) -> dict:
    subset = [details[i] for i in indices]
    if not subset:
        return {"n": 0}
    out = {"n": len(subset)}
    for k in subset[0]:
        vals = [d[k] for d in subset if d[k] is not None]
        if k not in ("csa", "csa_pre"):
            out[k] = sum(vals)
        else:
            out[k+"_n"] = len(vals)
            if vals:
                out[k] = round(sum(vals) / len(vals), 8)
                if with_intervals:
                    out[k+"_interval"] = interval(vals)
    if with_intervals:
        out["eos_interval"] = interval([d["eos"] for d in subset])
    return out


def binary_comparison(a: list[int], b: list[int]) -> dict:
    """Wilcoxon bilateral exacto condicionado al signo con todos los rangos no nulos empatados."""
    if len(a) != len(b) or not a or any(x not in (0, 1) for x in a + b):
        raise ValueError("Comparación binaria incompleta")
    cells = Counter(zip(a, b))
    left, right = cells[1, 0], cells[0, 1]
    result = {"n": len(a), "both": cells[1, 1], "neither": cells[0, 0], "a_only": left,
              "b_only": right, "delta": interval([x - y for x, y in zip(a, b)]),
              "wilcoxon_defined": int(left + right > 0)}
    if left + right:
        # Tras descartar ceros, |d|=1 para cada diferencia. La distribución
        # exacta de la suma de rangos es binomial por el rango medio común.
        result["wilcoxon_w"] = min(left, right) * (left + right + 1) / 2
        result["wilcoxon_p"] = exact_mcnemar_pvalue(left, right)
    return result


def stress_plan(texts: list[str]):
    targets = {i: p for i, t in enumerate(texts) if (p := perturb(t)) is not None}
    rng = random.Random(SEED)
    order = list(targets)
    rng.shuffle(order)
    swaps = {i: bool(rng.randrange(2)) for i in order}
    passes = []
    for reverse in (False, True):
        inputs = []
        for i in order:
            pair = [(i, False, texts[i]), (i, True, targets[i])]
            inputs.extend(pair[::-1] if (swaps[i] ^ reverse) else pair)
        passes.append(inputs)
    return targets, passes


def stress_details(texts: list[str], first: list[Observation], passes: list[list[Observation]]):
    targets, inputs = stress_plan(texts)
    if not targets or len(passes) != 2 or any(len(seq) != 2*len(targets) for seq in passes) or len(first) != len(texts):
        raise ValueError("Bloques de estrés incompletos")
    view = [{(i, v): obs for (i, v, _), obs in zip(plan, result)} for plan, result in zip(inputs, passes)]
    result = {}
    for i, alt in targets.items():
        a, b = [v[i, False] for v in view], [v[i, True] for v in view]
        changed_seg = boundaries(texts[i]) != boundaries(alt)
        record = {"segmentation_changed": int(changed_seg), "attempted": int(a[0].called),
                  "routing_changed": int(a[0].called != b[0].called),
                  "fallback_original_any": int(any(x.fallback for x in a)),
                  "fallback_variant_any": int(any(x.fallback for x in b)),
                  "truncated_any": int(any(x.truncated for x in a + b))}
        for field in ("exact", "lexical", "payload"):
            old = [getattr(x, field) for x in a]
            new = [getattr(x, field) for x in b]
            ref = getattr(first[i], field)
            record[field+"_changed_both"] = int(all(x != y for x, y in zip(old, new)))
            record[field+"_changed_either"] = int(any(x != y for x, y in zip(old, new)))
            record[field+"_control_unstable"] = int(old[0] != old[1])
            record[field+"_variant_unstable"] = int(new[0] != new[1])
            record[field+"_baseline_changed"] = int(any(x != ref for x in old))
            record[field+"_reproducible_change"] = int(old[0] == old[1] and new[0] == new[1] and old[0] != new[0])
            record[field+"_strict_change"] = int(record[field+"_reproducible_change"] and old[0] == ref)
        if not changed_seg and first[i].after is not None:
            record["comparable_slots"] = 1
            record["slots_changed_both"] = int(all(x.after != y.after for x, y in zip(a, b)))
        result[i] = record
    return result


def sum_stress(rows: dict, indices: Iterable[int]) -> dict:
    records = [rows[i] for i in indices if i in rows]
    keys = sorted(set().union(*(r.keys() for r in records)))
    return {"n": len(records), **{k: sum(row.get(k, 0) for row in records) for k in keys}}
