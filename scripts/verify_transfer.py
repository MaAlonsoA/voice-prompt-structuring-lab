"""Recuento independiente para la transferencia sintética de ADR-015."""
import argparse
from pathlib import Path

from scripts.verify_gate1_reports import check, counts, fields, load_report
from scripts.verify_spanish_calibration import METRICS, MINIMUM, CONTROL


def verify(data):
    fields(data, {"calibration","omission_table","state_criteria","passed"})
    d = data["calibration"]
    metrics = METRICS | {"state_exact"}
    axes = {
        "by_kind": (set(MINIMUM), 600),
        "by_scene": ({str(i) for i in range(60)}, 60),
        "by_form": ({str(i) for i in range(10)}, 360),
        "by_style": ({"spoken","compact"}, 1800),
    }
    fields(d, set(axes) | {"criteria", "total"})
    def row(r, n):
        fields(r, metrics)
        counts(r, metrics, n)
        check(n == r["n"] == r["accepted"] + r["alarm"] + r["unresolved"], "Total incompatible")
        check(r["capped"] <= r["invalid"] and r["unresolved"] == r["invalid"] + r["disagreed"],
              "Resolución incompatible")
        check(r["state_exact"] <= r["exact"] <= n - r["unresolved"], "Estado o máscara incorrectos")
        check(r["false_alarm"] <= r["alarm"] and r["false_accept"] <= r["accepted"] and
              r["false_alarm"] + r["false_accept"] <= n-r["unresolved"]-r["exact"], "Errores imposibles")
    row(d["total"], 3600)
    for axis, (labels, n) in axes.items():
        fields(d[axis], labels)
        for group in d[axis].values():
            row(group, n)
        for metric in metrics:
            check(sum(r[metric] for r in d[axis].values()) == d["total"][metric], "Desglose incompatible")
    fields(data["state_criteria"], MINIMUM)
    fields(d["criteria"], set(MINIMUM)|{"order"})
    counts(d["criteria"], d["criteria"], 1)
    counts(data["state_criteria"], MINIMUM, 1)
    counts(data, ["passed"], 1)
    for key, threshold in MINIMUM.items():
        r = d["by_kind"][key]
        if key in CONTROL:
            check(r["accepted"] == r["exact"] and r["false_alarm"] == r["alarm"] and
                  r["false_accept"] == r["missed_relation"] == 0, "Control fiel")
        else:
            check(r["exact"] <= r["alarm"] and r["false_accept"] == r["accepted"] and
                  r["false_alarm"] == 0, "Alteración")
        check(data["state_criteria"][key] == int(r["state_exact"] >= 2*threshold) and
              d["criteria"][key] == int(r["exact"] >= 2*threshold), "Corte por clase")
    check(d["criteria"]["order"] == int(d["total"]["unresolved"] <= 36), "Límite de discordancia")
    check(data["passed"] == int(all(d["criteria"].values()) and all(data["state_criteria"].values())),
          "Decisión de transferencia")
    table = data["omission_table"]
    fields(table, {x+y for x in "PVUX?" for y in "PVUX?"})
    counts(table, table, 600)
    om = d["by_kind"]["omission"]
    check(sum(table.values()) == 600 and table["UU"] >= om["state_exact"] and
          table["VV"] <= 600-om["exact"], "Silencio o prohibición")
    check(sum(v for k,v in table.items() if "?" in k) == om["invalid"] and
          sum(v for k,v in table.items() if "?" not in k and k[0] != k[1]) <= om["disagreed"],
          "Inconsistencia en el campo omitido")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    result = load_report(parser.parse_args().report)
    verify(result)
    print("OK", result["calibration"]["total"]["n"], "passed", result["passed"])
