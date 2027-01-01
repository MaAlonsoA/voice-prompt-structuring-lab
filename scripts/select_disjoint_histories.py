"""ADR-018. Una sola intervención por cuenta y texto en todo el inventario."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import warnings

from scripts.count_context_pairs import bounded, distinct, has_followup, priority, restrict, rows, stream
from scripts.count_spanish_histories import URL, eligible, normalized, read

ROOT = Path(__file__).resolve().parents[1]
MODES = {"any": False, "followup": True}


def available(trees):
    return sorted(restrict((r,opts) for r,opts in rows(trees) if distinct(opts)),
                  key=lambda p:priority(p[0]))


def select(candidates, need_followup):
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import coo_matrix

    costs, indexes, repeated = [], [], defaultdict(list)
    row_ix, col_ix, values, lower, upper = [], [], [], [], []

    def add_variable(row, cost):
        idx = len(costs)
        costs.append(cost)
        repeated["author",row["user_id"]].append(idx)
        repeated["text",normalized(row["text"])].append(idx)
        return idx

    def constrain(terms, lo, hi):
        for i,k in terms:
            row_ix.append(len(lower))
            col_ix.append(i)
            values.append(k)
        lower.append(lo)
        upper.append(hi)

    for i,(root,options) in enumerate(candidates):
        if not root.get("user_id"):
            continue
        xs = [(j,o) for j,o in enumerate(options) if o.get("user_id") and o["user_id"]!=root["user_id"]]
        if len(xs)<2 or need_followup and not any(has_followup([o]) for _,o in xs):
            continue
        r = add_variable(root,-1)
        opts = [(j,add_variable(o,0)) for j,o in xs]
        indexes.append((i,r,opts))
        constrain([(r,-2)]+[(k,1) for _,k in opts],0,0)
        if need_followup:
            constrain([(r,-1)]+[(k,1) for j,k in opts if has_followup([options[j]])],0,np.inf)
    if not costs:
        return [],0
    for ids in repeated.values():
        if len(ids)>1:
            constrain([(i,1) for i in ids],0,1)
    mat = coo_matrix((values,(row_ix,col_ix)),shape=(len(lower),len(costs))).tocsc()
    with warnings.catch_warnings():
        # SciPy reenvía explícitamente esta opción al solucionador HiGHS.
        warnings.filterwarnings("ignore",message="Unrecognized options detected: .*threads.*")
        res = milp(costs,integrality=np.ones(len(costs),dtype=int),bounds=Bounds(0,1),
                   constraints=LinearConstraint(mat,lower,upper),
                   options={"time_limit":600.0,"mip_rel_gap":0.0,"threads":1})
    if res.status not in (0,1) or res.x is None or not math.isfinite(res.mip_dual_bound):
        raise ValueError("No hay selección ni cota finita verificable")
    x = np.rint(res.x).astype(int)
    vals = mat@x
    if (np.max(np.abs(x-res.x))>1e-5 or np.any((x<0)|(x>1)) or
        np.any(vals<lower) or np.any(vals>upper)):
        raise ValueError("Solución no entera o inviable")
    selected = [[i]+[j for j,k in opts if x[k]] for i,r,opts in indexes if x[r]]
    bound = math.floor(-res.mip_dual_bound+1e-6)
    if abs(res.fun+len(selected))>1e-5 or len(selected)>bound:
        raise ValueError("Inconsistencia del objetivo")
    return selected,bound


def summarize(candidates, selected, bound, need_followup):
    authors,texts,seen = set(),set(),set()
    root_long = reply_long = followup = 0
    for idx in selected:
        if (len(idx)!=3 or any(type(i) is not int or i<0 for i in idx) or
            idx[0]>=len(candidates) or idx[1]>=idx[2]):
            raise ValueError("Clave de selección inválida")
        i,a,b = idx
        root,opts = candidates[i]
        if b>=len(opts) or root["role"]!="prompter" or root["parent_id"] is not None:
            raise ValueError("Raíz o índice inválido")
        replies = [opts[a],opts[b]]
        for k,r in enumerate([root]+replies):
            txt,uid = normalized(r["text"]),r.get("user_id")
            if (not uid or uid in authors or txt in texts or r["message_id"] in seen or
                not eligible(r) or not bounded(r,8 if k else 4)):
                raise ValueError("Falta elegibilidad o se repite un autor, texto o mensaje")
            if k and (r["parent_id"]!=root["message_id"] or r["role"]!="assistant"):
                raise ValueError("No es una respuesta directa")
            authors.add(uid)
            texts.add(txt)
            seen.add(r["message_id"])
        root_long += int(len(root["text"].split())>=80)
        reply_long += sum(len(o["text"].split())>=80 for o in replies)
        followup += int(has_followup(replies))
    n = len(selected)
    if (not n<=bound<=len(candidates) or need_followup and followup!=n or
        len(authors)!=len(texts) or len(authors)!=3*n):
        raise ValueError("Cota, unicidad o seguimiento incoherente")
    signature = hashlib.sha256(json.dumps(selected,separators=(",",":")).encode()).hexdigest()
    return dict(trees=n,upper_bound=bound,optimal=int(n==bound),authors=len(authors),
                distinct_texts=len(texts),root_long=root_long,reply_long=reply_long,
                with_followup=followup,selection_sha256=signature)


def solve(candidates, path, replay):
    if not path.resolve().is_relative_to((ROOT/".local").resolve()):
        raise ValueError("Los índices se reservan al directorio local")
    if len(candidates)!=2576:
        raise ValueError("No coincide el universo acotado de EXP-P39")
    report = {}
    for mode,need in MODES.items():
        dest = path.with_suffix("."+mode+".state")
        if replay:
            selected,bound = json.loads(dest.read_text())
        else:
            if dest.exists():
                raise FileExistsError("La selección debe ser nueva")
            selected,bound = select(candidates,need)
            with dest.open("x") as f:
                json.dump([selected,bound],f)
        report[mode] = summarize(candidates,selected,bound,need)
    if report["followup"]["trees"]>report["any"]["upper_bound"]:
        raise ValueError("La selección restringida excede la cota sin restricción")
    return report


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path)
    parser.add_argument("--state",type=Path,required=True)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    if not args.verify and (version("scipy"),version("numpy")) != ("1.18.1","2.6.0"):
        raise ValueError("Versiones fuera de protocolo")
    candidates = available(stream(read(args.archive, URL)))
    print(json.dumps(solve(candidates,args.state,args.verify),sort_keys=True,indent=2))
