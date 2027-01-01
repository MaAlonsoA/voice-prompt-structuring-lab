"""Recuento local independiente de los dos pases. No imprime ninguna salida por texto."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.verify_gate1_reports import check, load_report
from scripts.verify_object_reader import verify as verify_reader
from scripts.verify_spanish_calibration import MINIMUM
from scripts.verify_transfer import verify as verify_transfer
from src.eval.local_reader import ensure_private
from src.eval.spanish_bank import KINDS, assignment, digest
from src.eval.spanish_calibration import load_bank


def recount(groups, answers):
    n = len(groups)
    check(n in (300,600) and set(answers) == {(r,i,j) for r in range(2)
          for i in range(n) for j in range(6)}, "Recuento incompleto")
    by_kind = {kind: Counter({k:0 for k in ("n","exact","state_exact","alarm","accepted","invalid",
                                         "disagreed","unresolved","false_alarm","false_accept")})
               for kind in KINDS}
    table = Counter({x+y:0 for x in "PVUX?" for y in "PVUX?"})
    for i, group in enumerate(groups):
        for j, v in enumerate(group):
            row = by_kind[v.kind]
            row["n"] += 1
            lhs, rhs = [answers[r,i,j] for r in (0,1)]
            if v.kind == "omission":
                index = 3 if v.case.key.rules[0]=="P" else 1
                table["".join(x[index] if x is not None else "?" for x in (lhs,rhs))] += 1
            if lhs is None or rhs is None or lhs != rhs:
                row["invalid" if lhs is None or rhs is None else "disagreed"] += 1
                row["unresolved"] += 1
                continue
            # Oráculo de índices por intervención, independiente de Version.mask y mutate.
            a = 2*v.case.corrected
            expected = {"copy":set(),"paraphrase":set(),"numeric":{2-a},"scope":{1,3},
                        "reactivation":{a},"omission":{1 if v.case.key.rules[0]=="V" else 3}}[v.kind]
            key = v.case.key.values()
            differences = {pos for pos in range(4) if key[pos]!=lhs[pos]}
            row["exact"] += differences==expected
            row["state_exact"] += tuple(lhs)==v.state.values()
            row["alarm" if differences else "accepted"] += 1
            if bool(differences)!=bool(expected):
                row["false_alarm" if differences else "false_accept"] += 1
    passed = all(by_kind[k][metric]*300 >= minimum*n for k, minimum in MINIMUM.items()
                 for metric in ("state_exact","exact")) and sum(x["unresolved"] for x in by_kind.values())*100 <= n*6
    return by_kind,table,int(passed)


def check_report(groups, answers, data):
    if len(groups) == 300:
        verify_reader(data)
    else:
        verify_transfer(data)
    by_kind,table,passed = recount(groups, answers)
    for k,row in by_kind.items():
        check(all(data["calibration"]["by_kind"][k][metric]==v for metric,v in row.items()),
              "Discrepancia en " + k)
    check(table == data["omission_table"], "Discordancia en la tabla de silencios")
    check(passed == data["passed"], "Discrepancia en la decisión")


def load_blocks(folder, key, jobs, block_size):
    ensure_private(folder)
    answers = {}
    paths = sorted(folder.glob("*.state"))
    check(len(paths) == (len(jobs)+block_size-1)//block_size, "Cantidad incorrecta de bloques")
    for pos,path in enumerate(paths):
        signature, content = load_report(path)
        start = pos*block_size
        check(signature == digest(content) and content[:2] == [key,start] and
              path.name == f"{start:06d}.state", "Identidad de bloque incorrecta")
        for job, (values,capped) in zip(jobs[start:start+block_size],content[2],strict=True):
            check(job[:3] not in answers, "Entrada duplicada")
            answers[job[:3]] = None if capped or values is None else tuple(values)
    return answers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    from src.eval.local_reader import PREFIX_BLOCK, key_for
    from src.eval.spanish_bank import manifest
    groups = load_bank()
    jobs = list(assignment(groups))
    key = key_for(manifest(groups),jobs)
    answers = load_blocks(args.report.with_suffix(".blocks"),key,jobs,PREFIX_BLOCK)
    check_report(groups,answers,load_report(args.report))
    print("OK",len(answers),"presentaciones, comprobación independiente")


if __name__ == "__main__":
    main()
