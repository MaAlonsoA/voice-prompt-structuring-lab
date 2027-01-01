"""ADR-015. Puntuar una transferencia completa tras cerrar las lecturas."""
from __future__ import annotations

from collections import defaultdict

from src.eval.object_reader import diagnose
from src.eval.relations import MIN_EXACT, grade, total
from src.eval.spanish_bank import KINDS


def score(groups, readings):
    expected = {(r,i,j) for r in range(2) for i in range(600) for j in range(len(KINDS))}
    if set(readings) != expected or len(groups) != 600:
        raise ValueError("Se requieren 600 casos con seis variantes en los dos órdenes")
    buckets = {a:defaultdict(list) for a in ("by_kind","by_scene","by_form","by_style")}
    for i, group in enumerate(groups):
        if tuple(v.kind for v in group) != KINDS or any(v.case != group[0].case for v in group):
            raise ValueError("Versiones incompatibles")
        for j, v in enumerate(group):
            if v.case.idx != i:
                raise ValueError("Índice de caso incorrecto")
            row = grade(v, readings[0,i,j], readings[1,i,j], "reader")
            buckets["by_kind"][v.kind].append(row)
            buckets["by_scene"][str(v.case.scene_id)].append(row)
            buckets["by_form"][str(v.case.form)].append(row)
            buckets["by_style"]["compact" if v.compact else "spoken"].append(row)
    result = {axis:{key:total(rows) for key,rows in table.items()} for axis,table in buckets.items()}
    result["total"] = total(list(result["by_kind"].values()))
    result["criteria"] = {k:int(result["by_kind"][k]["exact"] >= 2 * minimum)
                          for k,minimum in MIN_EXACT.items()}
    result["criteria"]["order"] = int(result["total"]["unresolved"] <= 36)
    return diagnose(groups, readings, result)
