"""Recuento independiente de las firmas de ADR-005 en el nodo de cálculo.

No importa el programa de generación. No emite firmas ni datos individuales.
La salida local del cruce de concurrencia no conserva este tipo de estado.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path


def require(ok):
    if not ok:
        raise ValueError("El agregado no coincide con las diez observaciones archivadas")


def agreement(entries, field):
    """F1 mediante distancia entre histogramas en lugar de intersección."""
    counts = [Counter(map(tuple, obs[field])) for obs in entries if obs[field] is not None]
    matches = []
    for i, x in enumerate(counts):
        for y in counts[:i]:
            labels = set(x) | set(y)
            distance = sum(abs(x[k] - y[k]) for k in labels)
            total = sum(x.values()) + sum(y.values())
            matches.append(1 - distance/max(total,1))
    return matches


def verify(state, summary):
    done = state["completed"]
    require(len(done) == 24 and summary["complete"] == 1)
    n = 150
    active = {i for i, row in enumerate(done["A3_r0"]) if row["called"]}
    require(len(active) == 98)
    matches = {}
    for arm in ("A3","A2_free"):
        rounds = [done[arm+"_r"+str(i)] for i in range(10)]
        require(all(len(r)==n for r in rounds))
        require(all(len(done[arm+"_s"+str(i)]) == 192 for i in range(2)))
        for label, ids in (("all",set(range(n))), ("a3_called",active), ("a3_bypass",set(range(n))-active)):
            cells = [[r[i] for r in rounds] for i in sorted(ids)]
            obs = [x for cell in cells for x in cell]
            d = summary[arm]["repeats"][label]
            require(len(ids)==d["n"])
            for flag, key in (("called","calls"), ("truncated","truncated_runs"),
                              ("passed","passthrough_runs"), ("fallback","fallback_runs"),
                              ("empty","empty_runs"), ("repaired","repaired_runs")):
                require(sum(x[flag] for x in obs) == d[key])
            for attr, key in (("exact","eos"),("payload","stable_words")):
                flags = [all(x[attr] == cell[0][attr] for x in cell[1:]) for cell in cells]
                require(sum(flags) == d[key])
                if key=="eos":
                    matches[arm,label] = flags
            if arm == "A3":
                for att, key in (("before","csa_pre"), ("after","csa")):
                    values = [agreement(cell, att) for cell in cells]
                    require(sum(map(len,values)) == d[key+"_pairs"])
                    means = [math.fsum(v)/len(v) for v in values if v]
                    require(len(means) == d[key+"_n"])
                    if means:
                        require(abs(math.fsum(means)/len(means)-d[key]) <= 5.01e-9)
                    else:
                        require(key not in d)
    for label in ("all","a3_called"):
        a = matches["A3", label]
        b = matches["A2_free", label]
        paired = summary["paired_eos"][label]
        for key, x, y in (("both",1,1), ("neither",0,0), ("a_only",1,0), ("b_only",0,1)):
            require(sum(va==x and vb==y for va,vb in zip(a,b)) == paired[key])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    path = parser.parse_args().report
    verify(json.loads(path.with_suffix(".state").read_text()), json.loads(path.read_text()))
    print("VALIDATED 24 stages, 150 originals, 98 calls, EOS, CSA, paired tables")
