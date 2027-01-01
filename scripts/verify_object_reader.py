"""Verificar el criterio doble y la tabla de omisiones de ADR-015."""
import argparse
from pathlib import Path

from scripts.verify_gate1_reports import check, counts, fields, load_report
from scripts.verify_spanish_calibration import MINIMUM, verify as verify_base


def verify(data):
    fields(data, {"calibration", "omission_table", "state_criteria", "passed"})
    report = data["calibration"]
    verify_base(report, True)
    fields(data["state_criteria"], MINIMUM)
    counts(data["state_criteria"], MINIMUM, 1)
    counts(data, ["passed"], 1)
    for name, minimum in MINIMUM.items():
        check(data["state_criteria"][name] == int(report["by_kind"][name]["state_exact"] >= minimum),
              "Criterio incorrecto para el estado completo")
    check(data["passed"] == int(all(data["state_criteria"].values()) and report["r1_enabled"]),
          "Decisión incompatible con el doble control")
    table = data["omission_table"]
    fields(table, [x+y for x in "PVUX?" for y in "PVUX?"])
    counts(table, table, 300)
    omission = report["by_kind"]["omission"]
    check(sum(table.values()) == 300 and table["UU"] >= omission["state_exact"],
          "Tabla incompatible con las omisiones")
    check(sum(v for k,v in table.items() if "?" in k) == omission["invalid"], "Inválidos de omisión")
    check(sum(v for k,v in table.items() if k[0] != k[1] and "?" not in k) <= omission["disagreed"],
          "Discordancias del campo omitido")
    check(table["VV"] <= 300-omission["exact"], "El veto conservado no puede localizar la omisión")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    d = load_report(parser.parse_args().report)
    verify(d)
    print("OK", d["calibration"]["total"]["n"], "passed", d["passed"])
