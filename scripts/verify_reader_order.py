"""Comprobar el informe de ADR-014 sin leer ninguna respuesta individual."""
from __future__ import annotations

import argparse
from pathlib import Path

from scripts.verify_gate1_reports import check, counts, fields, load_report
from scripts.verify_spanish_calibration import METRICS, MINIMUM, verify as verify_reference


PAIR_METRICS = set(("n invalid same changed amounts_only rules_only both_changed full_swap "
                    "amounts_swapped rules_swapped both_correct only_left only_right both_wrong").split())
RULES = "PVUX?"
BLOCKS = ("AP", "BQ", "BP", "AQ")
PAIRS = ("AP_AQ","BP_BQ","AP_BP","AQ_BQ","AP_BQ","BP_AQ","first_P","first_Q")


def verify(data, original):
    verify_reference(original, True)
    flags = {"full_replay","review_checked","review_matches"}
    fields(data, flags | {"replay_totals","pairs","omissions","omission_table"})
    counts(data, flags, 1)
    check(data["review_matches"] <= data["review_checked"], "Revisión sin cotejo")
    totals = data["replay_totals"]
    fields(totals, METRICS | {"state_exact"})
    counts(totals, totals.keys(), 1800)
    check(totals["n"] == 1800 == totals["accepted"] + totals["alarm"] + totals["unresolved"],
          "Total de la réplica")
    if data["full_replay"]:
        check(totals == original["total"], "EXP-P33 no se reprodujo")
    fields(data["pairs"], PAIRS)
    for pair, groups in data["pairs"].items():
        fields(groups, {"all", *MINIMUM})
        for key, d in groups.items():
            n = 1800 if key == "all" else 300
            fields(d, PAIR_METRICS)
            counts(d, PAIR_METRICS, n)
            check(d["n"] == n == d["same"] + d["changed"] + d["invalid"], "Casos por cruce")
            check(d["changed"] == d["amounts_only"] + d["rules_only"] + d["both_changed"],
                  "Componentes de la discrepancia")
            check(d["both_correct"] + d["only_left"] + d["only_right"] + d["both_wrong"] + d["invalid"] == n,
                  "Aciertos de estado por parejas")
            check(d["only_left"] + d["only_right"] <= d["changed"] and d["both_correct"] <= d["same"],
                  "Aciertos y discrepancias contradictorios")
            check(d["amounts_swapped"] <= d["amounts_only"] + d["both_changed"] and
                  d["rules_swapped"] <= d["rules_only"] + d["both_changed"] and
                  d["full_swap"] <= d["changed"], "Intercambios imposibles")
            if pair == "AP_BQ" and (key == "all" or data["full_replay"]):
                prior = totals if key == "all" else original["by_kind"][key]
                check((d["invalid"], d["changed"], d["both_correct"]) ==
                      (prior["invalid"], prior["disagreed"], prior["state_exact"]),
                      "La tabla de la réplica no coincide")
        for metric in PAIR_METRICS:
            check(groups["all"][metric] == sum(groups[k][metric] for k in MINIMUM),
                  "Partición por clase incoherente")
    for key in ("all", *MINIMUM):
        for place in ("P","Q"):
            fixed = data["pairs"][f"A{place}_B{place}"][key]
            reordered = data["pairs"]["first_"+place][key]
            for metric in PAIR_METRICS - {"only_left","only_right"}:
                check(fixed[metric] == reordered[metric], "Comparación por primera mención")
    fields(data["omissions"], BLOCKS)
    for d in data["omissions"].values():
        fields(d, RULES)
        counts(d, RULES, 300)
        check(sum(d.values()) == 300, "Omisiones por cruce")
    cells = data["omission_table"]
    fields(cells, (x+y for x in RULES for y in RULES))
    counts(cells, cells.keys(), 300)
    for x in RULES:
        check(sum(cells[x+y] for y in RULES) == data["omissions"]["AP"][x] and
              sum(cells[y+x] for y in RULES) == data["omissions"]["BQ"][x],
              "Marginales de reglas omitidas")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    baseline = Path(__file__).resolve().parents[1] / "registry/gate1_es_reader.json"
    verify(load_report(args.report), load_report(baseline))
    print("OK", "4 x 1800")
