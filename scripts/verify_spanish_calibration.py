"""Recalcular los totales y la regla de ADR-012 usando solo recuentos públicos."""
from __future__ import annotations

import argparse
from pathlib import Path

from scripts.verify_gate1_reports import check, counts, fields, load_report


MINIMUM = dict(copy=285, paraphrase=285, numeric=270, scope=285, reactivation=270, omission=285)
CONTROL = ("copy", "paraphrase")
METRICS = set(("n exact accepted alarm false_accept false_alarm invalid disagreed unresolved capped "
               "wrong_only_amount wrong_only_authority alarms_extra missed_relation").split())


def verify(data, reader):
    keys = {"by_kind", "total", "splits", "by_scene", "by_form"}
    fields(data, keys | ({"criteria", "r1_enabled"} if reader else set()))
    metrics = METRICS | ({"state_exact"} if reader else set())

    def row(d, n, kind=None):
        fields(d, metrics)
        counts(d, metrics, n)
        check(d["n"] == n == d["accepted"] + d["alarm"] + d["unresolved"], "Total por condición")
        check(d["capped"] <= d["invalid"] and d["unresolved"] == d["invalid"] + d["disagreed"],
              "Identidad de incidencias")
        check(d["exact"] + d["unresolved"] <= n and d.get("state_exact",0) <= d["exact"],
              "Lecturas exactas")
        check(d["exact"] + d["false_alarm"] + d["false_accept"] + d["unresolved"] <= n,
              "Falsas alarmas y aceptaciones incorrectas")
        check(d["false_accept"] <= d["accepted"] and d["false_alarm"] <= d["alarm"],
              "Celdas de error incoherentes")
        check(d["wrong_only_amount"] + d["wrong_only_authority"] <= d["alarm"], "Falsa localización")
        if kind in CONTROL:
            check(d["exact"] == d["accepted"] and d["alarm"] == d["false_alarm"]
                  and d["false_accept"] == d["missed_relation"] == 0, "Control de fidelidad")
        elif kind:
            check(d["accepted"] == d["false_accept"] and d["false_alarm"] == 0
                  and d["exact"] <= d["alarm"], "Tipo de defecto")

    row(data["total"], 1800)
    for key, labels, n in [("by_kind", list(MINIMUM), 300),
                           ("by_scene", [str(i) for i in range(30)], 60),
                           ("by_form", [str(i) for i in range(10)], 180)]:
        group = data[key]
        fields(group, labels)
        for label in labels:
            row(group[label], n, label if key == "by_kind" else None)
        for metric in metrics:
            check(sum(v[metric] for v in group.values()) == data["total"][metric],
                  f"Partición incoherente en {key} y {metric}")

    axes = dict(long_source=150, retired_elsewhere=100, correction_on_allowed=150, compact=150)
    fields(data["splits"], axes)
    for axis, n in axes.items():
        group = data["splits"][axis]
        fields(group, set(MINIMUM)-set(CONTROL) if axis == "compact" else MINIMUM)
        for kind, sub in group.items():
            row(sub, n, kind)
            complement = {k:data["by_kind"][kind][k] - sub[k] for k in metrics}
            row(complement, 300-n, kind)
    for metric in metrics:
        check(sum(data["by_form"][str(i)][metric] for i in range(5,10)) ==
              sum(r[metric] for r in data["splits"]["long_source"].values()),
              "Estrato largo incoherente")
    if reader:
        criteria = {k:int(data["by_kind"][k]["exact"] >= minimum) for k,minimum in MINIMUM.items()}
        criteria["order"] = int(data["total"]["unresolved"] <= 18)
        fields(data["criteria"], criteria)
        counts(data["criteria"], criteria, 1)
        counts(data, ["r1_enabled"], 1)
        check(criteria == data["criteria"] and data["r1_enabled"] == int(all(criteria.values())),
              "Regla de continuación incompatible con ADR-012")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instrument", choices=("reader","minicheck"))
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    verify(load_report(args.report), args.instrument == "reader")
    print("OK", args.instrument, "1800 x 2")
