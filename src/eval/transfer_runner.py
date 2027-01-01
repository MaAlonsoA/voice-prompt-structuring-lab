"""ADR-015 y ADR-016. Separar registro, ejecución y recuento de la transferencia."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess

from scripts.check_object_measurements import check_report, load_blocks
from scripts.verify_gate1_reports import load_report
from scripts.verify_object_reader import verify as check_development
from scripts.verify_transfer import verify as check_transfer
from src.eval import transfer_bank as tb
from src.eval.local_reader import (
    LocalReader, PREFIX_BLOCK, ROOT, collect_blocks, ensure_private, file_digest, key_for,
)
from src.eval.object_reader import save
from src.eval.transfer_score import score

PRIOR = ROOT / "registry/gate1_es_object_mlx.json"
DESIGN = ROOT / "registry/gate1_es_transfer_design.json"
CODE = [ROOT / "src/eval" / filename for filename in (
    "object_reader.py", "local_reader.py", "relations.py", "spanish_calibration.py", "spanish_bank.py",
)]
EXTRA = [Path(tb.__file__), Path(__file__), Path(__file__).with_name("transfer_score.py")]
DEVELOPMENT_COMMIT = "54bf0acf68c085a6599fd9d983d4bd143ae6a442"


def require_success(report):
    check_development(report)
    if report["passed"]!=1:
        raise ValueError("El lector no está habilitado para pasar a transferencia")


def unchanged(path, revision="HEAD"):
    git = ["git","-C",str(ROOT)]
    rel = str(path.resolve().relative_to(ROOT))
    if subprocess.check_output(git+["show",revision+":"+rel]) != path.read_bytes():
        raise ValueError("Discrepancia con la versión registrada de " + rel)


def prerequisites():
    require_success(load_report(PRIOR))
    unchanged(PRIOR)
    for f in CODE:
        unchanged(f,DEVELOPMENT_COMMIT)
        unchanged(f)
    for f in EXTRA:
        unchanged(f)


def setup():
    prerequisites()
    groups = tb.bank()
    design = tb.manifest(groups)
    design["prerequisite_sha256"] = file_digest(PRIOR)
    jobs = list(tb.assignment(groups))
    if len(jobs)!=7200 or {job[:3] for job in jobs}!={(r,i,k) for r in (0,1)
                                                   for i in range(600) for k in range(6)}:
        raise ValueError("La asignación no cubre los dos pases")
    return groups, design, jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--freeze",action="store_true")
    mode.add_argument("--run",action="store_true")
    mode.add_argument("--verify",action="store_true")
    parser.add_argument("--weights",type=Path)
    parser.add_argument("--out",type=Path)
    args = parser.parse_args()
    groups,design,jobs = setup()
    if args.freeze:
        with DESIGN.open("x", encoding="utf-8") as f:
            json.dump(design,f,sort_keys=True,indent=2,allow_nan=False)
            f.write("\n")
        print("Fijar y versionar el manifiesto antes de ejecutar")
        return
    if not args.out or args.out.suffix!=".json" or args.run and (not args.weights or args.out.exists()):
        parser.error("Se necesita una salida y, al ejecutar, pesos y una ruta nueva")
    ensure_private(args.out)
    unchanged(DESIGN)
    if design!=load_report(DESIGN):
        raise ValueError("Cambio de manifiesto")
    key = key_for(design,jobs,EXTRA)
    folder = args.out.with_suffix(".blocks")
    if args.run:
        os.umask(0o077)
        os.environ["HF_HUB_OFFLINE"]="1"
        reader = LocalReader(args.weights)
        reader.check()
        readings = collect_blocks(groups,jobs,key,folder,reader.predict)
        result = score(groups,readings)
        check_transfer(result)
        save(args.out,result)
    data = load_report(args.out)
    answers = load_blocks(folder,key,jobs,PREFIX_BLOCK)
    check_report(groups,answers,data)
    if args.verify:
        readings = collect_blocks(groups,jobs,key,folder,None,False)
        if data!=score(groups,readings):
            raise ValueError("Los bloques no reproducen la transferencia completa")
    print("[DONE] transfer",len(jobs),"presentations")


if __name__ == "__main__":
    main()
