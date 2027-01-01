"""Comprobar referencias cruzadas de los registros usando el historial Git completo."""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[1]
TABLES = {
    "experiments_log": "exp_id", "failures_and_findings": "finding_id",
    "hypotheses": "hypothesis_id", "research_leads": "lead_id",
    "datasets_catalog": "dataset_id", "models_candidates": "model_id",
}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def validate(tables, commits, files):
    ids = {}
    hypotheses = {r["hypothesis_id"] for r in tables["hypotheses"]}
    for name, field in TABLES.items():
        rows = tables[name]
        keys = [r[field].strip() for r in rows]
        require(keys and all(keys) and len(set(keys)) == len(keys), "Identificador inválido en " + name)
        ids[name] = set(keys)
        for r in rows:
            if "date_utc" in r:
                date.fromisoformat(r["date_utc"])
            for key in ("hypothesis_ids", "hypothesis_id", "linked_hypothesis"):
                if key in r:
                    require(set(r[key].split(";")) <= hypotheses, "Hipótesis sin registrar")
    for r in tables["experiments_log"]:
        sha = r["git_commit"]
        if r["exp_id"] == "EXP-000":
            require(sha == "INITIAL_COMMIT" and r["n_items"] == "0", "Prerregistro inicial")
        else:
            require(re.fullmatch("[a-f0-9]{40}",sha) and sha in commits,
                    "Revisión ausente del historial en " + r["exp_id"])
        require(r["n_items"].isdigit(), "Denominador no entero en " + r["exp_id"])
    for r in tables["failures_and_findings"]:
        for ref in r["phase_or_exp"].split(";"):
            if ref.startswith("EXP-"):
                require(ref in ids["experiments_log"], "Experimento desconocido en " + r["finding_id"])
        require(r["doc_reference"] in files, "Falta documento de " + r["finding_id"])
    for r in tables["research_leads"]:
        require(r["reference"] in files, "Falta documento de " + r["lead_id"])
    return {name:len(keys) for name,keys in ids.items()}


def check():
    def git(*args):
        return subprocess.check_output(["git",*args],cwd=ROOT,text=True).splitlines()
    files = set(git("ls-files"))
    require(git("rev-parse","--is-shallow-repository") == ["false"], "Hace falta el historial completo")
    tables = {}
    for name in TABLES:
        with (ROOT / "registry" / (name+".csv")).open(encoding="utf-8",newline="") as f:
            tables[name] = list(csv.DictReader(f))
    return validate(tables, set(git("rev-list","HEAD")), files)


if __name__ == "__main__":
    print("OK", check())
