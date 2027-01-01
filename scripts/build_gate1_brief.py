"""Crear la página offline a partir de los agregados publicados del laboratorio."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.plan_sample_size import paired_ni_n
from scripts.verify_gate1_reports import load_report
from scripts.verify_spanish_calibration import MINIMUM, verify as calibration
from scripts.verify_reader_order import verify as order_check
from scripts.verify_stability_report import verify as stability

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs/resultados-puerta-1.html"
START, END = '<script id="data" type="application/json">', "</script>"
SUBSETS = ("all","a3_called","long_80","a3_bypass")


def published(stem):
    return load_report(ROOT/"registry"/(stem + ".json"))


def payload():
    reader = published("gate1_es_reader")
    control = published("gate1_es_minicheck")
    calibration(reader, True)
    calibration(control, False)
    order = published("gate1_es_reader_order")
    order_check(order, reader)
    order_summary = {pair:{group:{key:d[key] for key in ("n","changed","rules_only","amounts_only","both_changed")}
                             for group,d in categories.items()}
                     for pair,categories in order["pairs"].items() if not pair.startswith("first_")}
    metric_names = ("n", "exact", "alarm", "disagreed", "accepted", "unresolved", "false_accept")
    instruments = {}
    for tag, source in [("reader", reader),("control",control)]:
        axes = {"all":source["by_kind"], **{k:source["splits"][k]
                                        for k in ("long_source","retired_elsewhere")}}
        instruments[tag] = {axis:{key:{m:g[m] for m in metric_names} for key,g in group.items()}
                            for axis,group in axes.items()}
    sets = published("public_disjoint_histories")
    for group in sets.values():
        if not (group["authors"] == group["distinct_texts"] == 3*group["trees"]
                and group["trees"] == group["upper_bound"] and group["optimal"] == 1):
            raise ValueError("Revisar el inventario de autores")
    series = []
    for name, cross, labels in [
        ("q4",False,{"A3":"Qwen 4 · Estructura","A2_free":"Qwen 4 · Libre"}),
        ("concurrency",True,{"one":"Qwen 4 · Una petición","four":"Qwen 4 · Hasta cuatro"}),
        ("9b",False,{"A3":"9B · Estructura","A2_free":"9B · Libre"}),
    ]:
        path = ROOT/"registry"/f"gate1_stability_{name}.json"
        if not path.exists() and name != "q4":
            continue
        data = load_report(path)
        stability(data, crossover=cross)
        lines = []
        for arm,label in labels.items():
            groups = data[arm]["repeats"]
            lines.append({"label":label,"groups":{
                g:{k:groups[g][k] for k in ("n","eos","stable_words","csa","unchanged_all") if k in groups[g]}
                for g in SUBSETS}})
        series.append({"name":name,"lines":lines})
    pilot = published("gate1_pilot_v2")
    private = pilot["denominators"]["primary_private"]
    public = pilot["denominators"]["primary_public"]
    context = sum(pilot["denominators"]["context_"+k]["items"] for k in ("private","public"))
    ni = {f"{m}_{p}": [paired_ni_n(q/100, margin=m/1000, power=p/100) for q in range(1,21)]
          for m in (5,10) for p in (80,90)}
    return {
        "order":order_summary, "silent":order["omission_table"],
        "readers": instruments, "criteria": MINIMUM, "checks": sum(reader["criteria"].values()),
        "ambiguous": reader["total"]["unresolved"], "valid_omission":reader["by_kind"]["omission"]["state_exact"],
        "series":series, "ni":ni, "context":context, "n":public["items"]+private["items"],
        "long":public["long_inputs"]+private["long_inputs"],
        "modified":context-pilot["context"]["blind_a3_qwen4_guarded"]["unchanged"],
        "public_groups":pilot["public_groups"]["distinct_dialogues"],
        "private_windows":pilot["quality_checks"]["private_unique_histories"],
        "disjoint":sets["any"]["trees"], "with_followup":sets["followup"]["trees"],
        "spanish":published("public_spanish_histories")["user_followup"]["trees"],
        "spanish_long":published("public_spanish_histories")["followup_long"]["trees"],
    }


def render(html, obj):
    before, start, rest = html.partition(START)
    _,end,after = rest.partition(END)
    if not start or not end or START in after:
        raise ValueError("Marcador de datos ausente o duplicado")
    raw = json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(",",":")).replace("<","\\u003c")
    return before+start+raw+end+after


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    before = PAGE.read_text(encoding="utf-8")
    after = render(before, payload())
    if args.check:
        if before != after:
            raise SystemExit("La página no refleja los agregados actuales")
    else:
        PAGE.write_text(after,encoding="utf-8")
    print("OK", PAGE.name)
