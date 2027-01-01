"""Comprobar el esquema público y los recuentos de los diagnósticos de Puerta 1.

Uso desde la raíz con python3 -m scripts.verify_gate1_reports smoke informe.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def check(ok, label):
    if not ok:
        raise ValueError(label)


def fields(d, keys):
    check(type(d) is dict and d.keys() == set(keys), "Campos inesperados o ausentes")


def counts(d, keys, maximum):
    for key in keys:
        check(type(d[key]) is int and 0 <= d[key] <= maximum, "Recuento inválido en " + key)


def no_duplicates(pairs):
    d = dict(pairs)
    check(len(d) == len(pairs), "Clave JSON duplicada")
    return d


def load_report(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=no_duplicates)


def margins(d, n, a, b):
    counts(d, ("n", "both", "neither", "a_only", "b_only"), n)
    check(d["n"] == n == d["both"] + d["neither"] + d["a_only"] + d["b_only"],
          "Total de la tabla pareada")
    check(d["both"] + d["a_only"] == a and d["both"] + d["b_only"] == b,
          "Marginales incompatibles")


def verify_smoke(data):
    """ADR-009. Las tablas de comparación usan el éxito en ambos órdenes."""
    versions, langs = ("v15", "v16"), ("es", "en")
    forms = ("clean", "within", "across", "mention")
    pairs = ("clean_within", "clean_across", "within_across")
    metrics = set(("ordered current other previous foreign previous_without_current exact empty "
                   "limit output_unstable ordered_unstable ordered_both limit_any empty_any").split())
    fields(data, ["n", "versions", "paired"])
    counts(data, ["n"], 192)
    check(data["n"] == 192, "Banco incompleto")
    fields(data["versions"], versions)
    p = data["paired"]
    fields(p, (*versions, "by_version"))
    totals = {}
    for v, by_language in data["versions"].items():
        fields(by_language, langs)
        for lang, by_form in by_language.items():
            fields(by_form, forms)
            for form, d in by_form.items():
                fields(d, metrics | {"input_tokens", "families_both_directions", "n"})
                counts(d, metrics | {"n"}, 24)
                counts(d, ["input_tokens"], 24 * 1024)
                counts(d, ["families_both_directions"], 12)
                check(d["n"] == 24 and d["input_tokens"] >= 24, "Tamaño de celda")
                ok = totals[v, lang, form] = d["ordered_both"]
                check(ok <= d["ordered"] <= min(d["current"], d["other"], 24 - d["foreign"]),
                      "Cifras incompatibles con la secuencia")
                check(d["ordered"] <= (d["previous"] if form == "mention" else 24 - d["previous"]),
                      "Antecedente incompatible")
                check(d["previous_without_current"] <= min(d["previous"], 24 - d["current"]),
                      "Rectificación incompatible")
                check(d["ordered"] - ok <= d["ordered_unstable"] <= min(24 - ok, d["output_unstable"]),
                      "Repeticiones incompatibles")
                check(max(0, ok - 12) <= d["families_both_directions"] <= ok // 2, "Inversión de cantidades")
                for key in ("limit", "empty"):
                    check(d[key] <= d[key+"_any"] <= d[key] + d["output_unstable"], "Terminación")

    def compare(d, a, b):
        fields(d, ["n", "both", "neither", "a_only", "b_only"])
        margins(d, 24, totals[a], totals[b])

    fields(p["by_version"], langs)
    for lang in langs:
        fields(p["by_version"][lang], forms)
        for f in forms:
            compare(p["by_version"][lang][f], ("v15", lang, f), ("v16", lang, f))
    for v in versions:
        fields(p[v], ["by_form", "by_language"])
        fields(p[v]["by_language"], forms)
        for f in forms:
            compare(p[v]["by_language"][f], (v, "en", f), (v, "es", f))
        fields(p[v]["by_form"], langs)
        for lang in langs:
            fields(p[v]["by_form"][lang], pairs)
            for name in pairs:
                a, b = name.split("_")
                compare(p[v]["by_form"][lang][name], (v, lang, a), (v, lang, b))


if __name__ == "__main__":
    validators = {"smoke": verify_smoke}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", choices=validators)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    validators[args.study](load_report(args.report))
    print("OK", args.study)
