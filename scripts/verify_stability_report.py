"""Comprobar el agregado de 24 etapas de ADR-005 o ADR-008 antes de publicarlo.

Uso con python3 -m scripts.verify_stability_report [--crossover] informe.json
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

from scripts.verify_gate1_reports import check, counts, fields, load_report, margins


ORIGINALS = dict(all=150, public=90, private=60, long_80=21, prior_30=30, a3_called=98, a3_bypass=52)
ELIGIBLE = dict(all=96, public=46, private=50, long_80=21, prior_30=28, a3_called=79, a3_bypass=17,
                same_boundaries=14, different_boundaries=82)
PARTITIONS = (("public", "private"), ("a3_called", "a3_bypass"))
R, PAIRS = 10, 45
ITEMS = set("n eos stable_words attempted unchanged_all fallback_any fallback_all".split())
RUNS = set(("calls fallback_runs passthrough_runs post_call_passthrough_runs repaired_runs "
            "truncated_runs empty_runs unique_outputs").split())
META = set("csa_n csa_perfect csa_pre_n csa_pre_perfect valid_all".split())
STRESS = set(("n segmentation_changed attempted routing_changed fallback_original_any "
              "fallback_variant_any truncated_any").split())
SIGNALS = ("exact", "lexical", "payload")
TESTS = ("changed_both", "changed_either", "control_unstable", "variant_unstable",
         "baseline_changed", "reproducible_change", "strict_change")
STRESS.update(f"{signal}_{metric}" for signal in SIGNALS for metric in TESTS)


def real(value, lower, upper):
    check(type(value) in (float, int) and math.isfinite(value) and lower <= value <= upper,
          "Estadístico fuera de rango")


def interval(d, n, mean, lower=0):
    fields(d, ("n", "mean", "ci_low", "ci_high", "degenerate"))
    counts(d, ("n",), n)
    counts(d, ("degenerate",), 1)
    for k in ("mean", "ci_low", "ci_high"):
        real(d[k], lower, 1)
    check(d["n"] == n and abs(d["mean"]-mean) < 1e-8, "Intervalo y estimación incompatibles")
    check(d["ci_low"] <= d["ci_high"], "Intervalo invertido")
    if d["degenerate"]:
        check(d["ci_low"] == d["ci_high"] == d["mean"], "Intervalo constante incompatible")


def partitions(group, parts, additive):
    for x, y in parts:
        for key in additive:
            check(group["all"].get(key, 0) == group[x].get(key, 0) + group[y].get(key, 0),
                  f"Partición incoherente de {key} en {x} y {y}")


def verify_repeats(group, structured):
    fields(group, ORIGINALS)
    additive = ITEMS | RUNS
    if structured:
        additive |= META | {"parsed_runs", "csa_pairs", "csa_pre_pairs"}
    for name, n in ORIGINALS.items():
        d = group[name]
        keys = additive.copy()
        if name == "all":
            keys.add("eos_interval")
        if structured:
            counts(d, META, n)
            for key in ("csa", "csa_pre"):
                denom = d[key + "_n"]
                if denom:
                    keys.add(key)
                    real(d[key], 0, 1)
                    if name == "all":
                        keys.add(key + "_interval")
                        interval(d[key+"_interval"], denom, d[key])
            counts(d, ("parsed_runs",), n*R)
            counts(d, ("csa_pairs", "csa_pre_pairs"), n*PAIRS)
            check(d["csa_n"] == n and d["csa_pairs"] == n*PAIRS, "Pares de categorías incompletos")
            check(d["valid_all"] <= d["csa_pre_n"] <= d["attempted"], "Cobertura previa incoherente")
            check(d["valid_all"]*R <= d["parsed_runs"] <= d["calls"], "Estructuras analizables")
            check(d["csa_pre_perfect"] <= d["csa_pre_n"], "Acuerdo previo imposible")
            check(max(d["valid_all"]*PAIRS, d["csa_pre_n"]) <= d["csa_pre_pairs"] <= d["csa_pre_n"]*PAIRS,
                  "Pares de categorías previas")
        fields(d, keys)
        counts(d, ITEMS, n)
        counts(d, RUNS, n*R)
        check(d["n"] == n and d["calls"] == R*d["attempted"], "Llamadas por entrada")
        if not structured or name == "a3_called":
            check(d["attempted"] == n, "Faltan llamadas")
        if structured and name == "a3_bypass":
            check(d["attempted"] == 0 and d["eos"] == n, "Ruta de paso directo")
        check(d["passthrough_runs"] == n*R-d["calls"]+d["post_call_passthrough_runs"],
              "Paso antes y después de consultar")
        check(d["fallback_all"] <= d["fallback_any"] <= d["attempted"], "Retornos al dictado")
        check(d["fallback_all"]*R <= d["fallback_runs"] <= d["fallback_any"]*R, "Retornos por ronda")
        check(d["unchanged_all"] <= d["eos"], "Texto intacto pero inestable")
        check(2*n-d["eos"] <= d["unique_outputs"] <= R*(n-d["eos"])+d["eos"], "Salidas únicas")
    interval(group["all"]["eos_interval"], 150, group["all"]["eos"]/150)
    partitions(group, PARTITIONS, additive)
    if structured:
        for attr in ("csa", "csa_pre"):
            for x, y in PARTITIONS:
                num = sum(group[g].get(attr, 0)*group[g][attr+"_n"] for g in (x,y))
                mean = num/max(group["all"][attr+"_n"], 1)
                check(abs(mean - group["all"].get(attr,0)) < 1.1e-8, "Media por entrada incompatible")


def verify_stress(group, structured):
    fields(group, ELIGIBLE)
    optional = {"comparable_slots", "slots_changed_both"}
    for name, n in ELIGIBLE.items():
        d = group[name]
        count = n-d["segmentation_changed"] if structured else 0
        keys = STRESS | (optional if count else set())
        fields(d, keys)
        counts(d, keys, n)
        check(d["n"] == n and d.get("comparable_slots",0) == count, "Casos de puntuación")
        check(d.get("slots_changed_both",0) <= count, "Categorías no comparables")
        if name in ("all", "different_boundaries", "same_boundaries"):
            check(d["segmentation_changed"] == (0 if name == "same_boundaries" else 82),
                  "Fronteras de la segmentación")
        if name == "all":
            check(d["attempted"] == (79 if structured else 96), "Denominador de estrés")
        for attr in SIGNALS:
            m = {k:d[f"{attr}_{k}"] for k in TESTS}
            check(m["strict_change"] <= m["reproducible_change"] <= m["changed_both"] <= m["changed_either"],
                  "Cambios en ambos órdenes")
            check(m["control_unstable"] <= m["baseline_changed"] <= n-m["strict_change"],
                  "Control de referencia incompatible")
            check(max(m["variant_unstable"],m["control_unstable"]) <= n-m["reproducible_change"],
                  "Cambio reproducible e inestable")
    partitions(group, PARTITIONS+(("same_boundaries", "different_boundaries"),), STRESS | optional)


def verify_pair(d, n, a, b):
    base = {"n", "both", "neither", "a_only", "b_only", "delta", "wilcoxon_defined"}
    margins(d, n, a, b)
    left, right = d["a_only"], d["b_only"]
    m = left + right
    counts(d, ("wilcoxon_defined",), 1)
    check(d["wilcoxon_defined"] == int(m>0), "Contraste con todos los rangos nulos")
    interval(d["delta"], n, (left-right)/n, lower=-1)
    check(d["delta"]["degenerate"] == int(m == 0 or max(left,right) == n), "Dispersión pareada")
    if m:
        base |= {"wilcoxon_w","wilcoxon_p"}
        k = min(left,right)
        real(d["wilcoxon_w"], 0, m*(m+1)/2)
        real(d["wilcoxon_p"], 0, 1)
        p = min(1., 2 * sum(math.comb(m,i) for i in range(k+1)) / (2**m))
        check(d["wilcoxon_w"] == k*(m+1)/2 and d["wilcoxon_p"] == p, "Contraste de discordancias")
    fields(d, base)


def verify(data, *, crossover=False):
    arms = ("one", "four") if crossover else ("A3", "A2_free")
    design = dict(n=150, r=10, complete=1, planned=24, stages=24, max_tokens=900, seed=42)
    if crossover:
        design.update(one_first=5, four_first=5)
    fields(data, set(design) | set(arms) | {"paired_eos"})
    for k, v in design.items():
        check(type(data[k]) is int and data[k] == v, "Diseño incompleto o distinto en " + k)
    for arm in arms:
        obj = data[arm]
        fields(obj, ("runs", "n_still_identical", "stress", "repeats"))
        counts(obj, ("runs", "n_still_identical"), 150)
        check(obj["runs"] == R and obj["n_still_identical"] == obj["repeats"]["all"]["eos"],
              "Rondas o igualdad exacta")
        verify_repeats(obj["repeats"], arm != "A2_free")
        verify_stress(obj["stress"], arm != "A2_free")
    fields(data["paired_eos"], ("all", "a3_called"))
    for name, d in data["paired_eos"].items():
        verify_pair(d, ORIGINALS[name], *(data[a]["repeats"][name]["eos"] for a in arms))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crossover", action="store_true")
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    verify(load_report(args.report), crossover=args.crossover)
    print("OK", "24/24")
