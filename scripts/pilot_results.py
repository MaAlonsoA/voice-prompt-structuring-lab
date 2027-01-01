"""Publica solo indicadores agregados del piloto v2. No copia metadatos de texto.

Se invoca desde la raíz con python -m scripts.pilot_results. Requiere la
puntuación, la auditoría de emparejamientos y el recuento de oportunidades.
La salida se revisa antes de incorporarla al registro.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.verify_gate1_cache import ARMS, VARIANTS
from src.eval.metrics import exact_mcnemar_pvalue, holm_bonferroni


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _counts(obj: dict, fields) -> dict:
    out = {k: obj[k] for k in fields}
    _check(all(type(v) is int and 0 <= v < 100_000 for v in out.values()), "Recuento inválido")
    return out


def _rates(obj: dict, fields) -> dict:
    out = {k: obj[k] for k in fields}
    _check(all(type(v) in (float, int) and 0 <= v <= 1 for v in out.values()), "Tasa inválida")
    return out


def _interval(obj: dict, n: int) -> dict:
    value = _rates(obj, ("mean", "ci_low", "ci_high"))
    _check(n > 0 and value["ci_low"] <= value["mean"] <= value["ci_high"], "Intervalo inválido")
    hits = round(n * value["mean"])
    _check(round(hits / n, 4) == value["mean"], "Tasa incompatible con el denominador")
    return {"events": hits, "n": n, **value}


def project(scores: dict, audit: dict, base: dict) -> dict:
    """Selecciona claves fijas, comprueba los pares y reconstruye recuentos enteros."""
    _check(scores["bench_version"] == "v2" and scores["scope"] == "exploratory_pilot_only",
           "Banco incompatible")
    _check(set(scores["arms"]) == set(ARMS), "Falta una condición")
    arms = {}
    for key in ARMS:
        a = scores["arms"][key]
        stats = {m: _interval(a[m], _counts(a["n_counts"], [m.lower()])[m.lower()])
                 for m in ("AIR", "CCOR", "RIL", "HIR", "CODR")}
        stats.update(_rates(a, ("AIR_PUBLIC_GOLD", "AIR_PRIVATE_GOLD", "LIEC", "PER")))
        stats["unchanged"] = {s: _counts(audit["unchanged"][s], [key])[key]
                              for s in ("primary", "clean_ctrl")}
        if key.startswith("A3_"):
            stats["structure"] = _counts(a["meta"], ("parsed_ok", "fallbacks", "passthroughs",
                                                       "repaired_literal_items", "repaired_prohibition_items",
                                                       "repaired_deictic_items"))
        arms[key] = stats

    denominators = {}
    common = ("items", "distinct_inputs", "long_inputs")
    for group in ("primary_public", "primary_private", "context_public", "context_private"):
        extras = (("permission_inputs", "literal_inputs", "critical_inputs", "retraction_inputs",
                   "retraction_units", "active_units", "critical_units") if group.startswith("primary")
                  else ("deictic_inputs", "unchanged_reference_prompts"))
        denominators[group] = _counts(base[group], common + extras)
    for metric, field in (("AIR", "active_units"), ("CCOR", "critical_units"), ("RIL", "retraction_units")):
        total = sum(denominators[k][field] for k in ("primary_public", "primary_private"))
        _check(all(x[metric]["n"] == total for x in arms.values()), "Unidades de referencia incompatibles")

    ctx = scores["blind_ctx"]
    n = _counts(ctx, ["n_total"])["n_total"]
    _check(n == 60 and ctx["n_private_recovered"] == 20 and ctx["n_canard"] == 40, "Banco inesperado")
    conditions = {}
    p_values = []
    for v in VARIANTS:
        item = {"agreement": _interval(ctx[v]["RRA"], n), **_rates(ctx[v], ["DCR"])}
        item["unchanged"] = _counts(audit["context_unchanged"], [v])[v]
        if v != "direct_raw":
            pairs = scores["context_paired_counts"][v]
            for split, expected in (("all", n), ("modified", n - item["unchanged"])):
                cells = _counts(pairs[split], ("both", "neither", "raw_only", "variant_only"))
                _check(sum(cells.values()) == expected, "Suma de pares incorrecta")
                item[split] = cells
            all_cases = item["all"]
            _check(all(item["modified"][k] <= val for k, val in all_cases.items()), "Subconjunto imposible")
            _check(all_cases["both"] + all_cases["raw_only"] ==
                   conditions["direct_raw"]["agreement"]["events"], "Control incoherente")
            _check(all_cases["both"] + all_cases["variant_only"] ==
                   item["agreement"]["events"], "Variante incoherente")
            p_values.append(exact_mcnemar_pvalue(all_cases["raw_only"], all_cases["variant_only"]))
            item.update(_rates(ctx[v], ("p_value_holm",)))
        conditions[v] = item
    for v, adj in zip(VARIANTS[1:], holm_bonferroni(p_values)):
        _check(conditions[v]["p_value_holm"] == round(adj, 4), "Corrección de Holm incompatible")

    det = scores["determinism"]
    return {
        "denominators": denominators,
        "public_groups": _counts(audit["public_groups"], ("matched", "distinct_dialogues", "unresolved")),
        "quality_checks": _counts(audit, ("private_overlap", "private_unique_histories",
                                           "private_with_retractions", "reference_parse_ok")),
        "arms": arms,
        "context": conditions,
        "determinism": {**_counts(det, ("n_items", "R")), **_rates(det, ("A3_EOS", "A3_CSA", "A2_FREE_EOS_R3"))},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("scores", "audit", "denominators"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    inputs = [json.loads(p.read_text(encoding="utf-8")) for p in (args.scores, args.audit, args.denominators)]
    print(json.dumps(project(*inputs), indent=2, allow_nan=False))
