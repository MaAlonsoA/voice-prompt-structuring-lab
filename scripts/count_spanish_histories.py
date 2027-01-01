"""Contar seguimientos de OpenAssistant en español sin publicar mensajes ni identidades.

Inventario de fuentes. No puntúa modelos, selecciona respuestas ni construye un test.
"""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import io
import json
from pathlib import Path
import unicodedata
import urllib.request

REVISION = "179dd21fc55192153d94adb0e0ce8f69e222bf75"
URL = ("https://huggingface.co/datasets/OpenAssistant/oasst2/resolve/"
       + REVISION + "/2023-11-05_oasst2_ready.trees.jsonl.gz")
FILE_SHA = "7a886a16ccfc1173c4f00a6897523e3c95b2785a86ee44a18a98f4f2807ee29b"
FLAT_URL = URL.replace(".trees.", ".messages.")
FLAT_SHA = "a9f240c4c77aa1378364f70d37e753c07ba284e247b019d700e1947a0e5da751"


def eligible(row):
    return (row.get("lang") == "es" and row.get("deleted") is False
            and row.get("synthetic") is False and row.get("review_result") is True
            and bool((row.get("text") or "").strip()))


def normalized(text):
    return unicodedata.normalize("NFC", " ".join(text.split())).casefold()


def inventory(trees):
    seen_trees, seen_messages = set(), set()
    totals = Counter()
    strata = ("root", "root_long", "user_followup", "followup_long", "followup_with_reply",
              "followup_long_with_reply", "same_contributor", "same_contributor_long",
              "same_contributor_with_reply", "same_contributor_long_with_reply", "third_user_turn_or_later")
    data = {label: [] for label in strata}
    for tree in trees:
        tree_id, root = tree["message_tree_id"], tree["prompt"]
        if not tree_id or root["message_id"] != tree_id or tree_id in seen_trees or tree["tree_state"] != "ready_for_export":
            raise ValueError("Árbol repetido o sin revisar")
        seen_trees.add(tree_id)

        def walk(node, parent, depth, chain, same):
            user = depth % 2 == 0
            mid = node["message_id"]
            if (not mid or mid in seen_messages or node["parent_id"] != parent
                    # El archivo anidado guarda la clave en el árbol, no en cada nodo.
                    or node["message_tree_id"] not in (None, tree_id)
                    or node["role"] != ("prompter" if user else "assistant")):
                raise ValueError("Rama incoherente")
            seen_messages.add(mid)
            totals["nested_missing_tree_id"] += int(node["message_tree_id"] is None)
            if node["lang"] == "es":
                totals["spanish_tagged"] += 1
                if user:
                    totals["spanish_user_tagged"] += 1
            chain = chain and eligible(node)
            if user and chain:
                same = same and bool(node.get("user_id")) and node["user_id"] == root.get("user_id")
                long = len(node["text"].split()) >= 80
                rec = (tree_id, normalized(root["text"]), normalized(node["text"]), node.get("user_id"))
                if depth == 0:
                    data["root"].append(rec)
                    if long:
                        data["root_long"].append(rec)
                else:
                    reply = any(eligible(child) for child in node["replies"])
                    for label in (["user_followup"] + (["same_contributor"] if same else [])):
                        prefix = "followup" if label == "user_followup" else label
                        data[label].append(rec)
                        if long:
                            data[prefix+"_long"].append(rec)
                        if reply:
                            data[prefix+"_with_reply"].append(rec)
                            if long:
                                data[prefix+"_long_with_reply"].append(rec)
                    if depth >= 4:
                        data["third_user_turn_or_later"].append(rec)
            for child in node["replies"]:
                walk(child, mid, depth+1, chain, same)

        walk(root, None, 0, True, True)

    totals.update(trees=len(seen_trees), messages=len(seen_messages))
    result = {"archive": dict(totals)}
    for label, rows in data.items():
        result[label] = {
            "messages": len(rows), "trees": len({r[0] for r in rows}),
            "normalized_roots": len({r[1] for r in rows}),
            "normalized_user_texts": len({r[2] for r in rows}),
            "contributor_ids": len({r[3] for r in rows if r[3]}),
            "missing_contributor": sum(not r[3] for r in rows),
        }
    return result


def run(blob):
    if hashlib.sha256(blob).hexdigest() != FILE_SHA:
        raise ValueError("No coincide la revisión pública")
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as stream:
        return inventory(json.loads(line) for line in stream)


def verify_flat(blob, result):
    """Segunda lectura desde cada seguimiento hacia su raíz, sin texto persistente."""
    if hashlib.sha256(blob).hexdigest() != FLAT_SHA:
        raise ValueError("No coincide la revisión tabular")
    nodes = {}
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as stream:
        for line in stream:
            row = json.loads(line)
            mid = row["message_id"]
            if mid in nodes or row["tree_state"] != "ready_for_export":
                raise ValueError("Identificador de fila repetido o sin revisar")
            nodes[mid] = (row["parent_id"], row["message_tree_id"], row["role"] == "prompter",
                          eligible(row), row.get("user_id"), len((row["text"] or "").split()) >= 80)
    if len(nodes) != result["archive"]["messages"]:
        raise ValueError("Diferente cantidad de mensajes")
    with_reply = {x[0] for x in nodes.values() if not x[2] and x[3]}
    counts, ids = Counter(), {k:set() for k in result if k != "archive"}
    for mid, (parent, tree, user, ok, author, long) in nodes.items():
        if not (user and ok):
            continue
        path, same = set(), bool(author)
        p = mid
        while p is not None:
            if p in path or p not in nodes or nodes[p][1] != tree:
                raise ValueError("Cadena inválida")
            path.add(p)
            if not nodes[p][3]:
                break
            if nodes[p][2] and nodes[p][4] != author:
                same = False
            p = nodes[p][0]
        if p is not None:
            continue
        if tree not in path:
            raise ValueError("La raíz no forma parte del historial")
        flags = {"root": parent is None, "root_long": parent is None and long}
        if parent is not None:
            reply = mid in with_reply
            flags.update(user_followup=True, followup_long=long, followup_with_reply=reply,
                         followup_long_with_reply=long and reply, same_contributor=same,
                         same_contributor_long=same and long, same_contributor_with_reply=same and reply,
                         same_contributor_long_with_reply=same and long and reply,
                         third_user_turn_or_later=len(path) >= 5)
        for k, keep in flags.items():
            if keep:
                counts[k] += 1
                ids[k].add(tree)
    for k in ids:
        if (counts[k], len(ids[k])) != (result[k]["messages"], result[k]["trees"]):
            raise ValueError("Las dos representaciones discrepan en " + k)


def read(path, url):
    if path:
        return path.read_bytes()
    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--flat", type=Path)
    args = parser.parse_args()
    result = run(read(args.archive, URL))
    verify_flat(read(args.flat, FLAT_URL), result)
    print(json.dumps(result, indent=2))
