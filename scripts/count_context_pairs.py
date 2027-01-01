"""ADR-017. Contar ternas de una pregunta y dos respuestas de una misma raíz."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import io
import itertools
import json
from pathlib import Path
import re

from scripts.count_spanish_histories import FILE_SHA, URL, eligible, normalized, read


def priority(row):
    return hashlib.sha256(("42:"+row["message_id"]).encode("utf-8")).digest()


def bounded(row, minimum):
    text = normalized(row["text"])
    return minimum <= len(text.split()) <= 160 and not re.search(
        r"(?:https?://|www\.|\S+@\S+|<\||\|>|\[/?inst\])",text)


def rows(trees):
    tree_ids = set()
    for tree in trees:
        root = tree["prompt"]
        if (tree["tree_state"]!="ready_for_export" or root["role"]!="prompter" or
            root["message_id"]!=tree["message_tree_id"] or root["message_id"] in tree_ids or
            root["parent_id"] is not None):
            raise ValueError("Árbol incoherente")
        tree_ids.add(root["message_id"])
        if not eligible(root):
            continue
        options = []
        for option in root["replies"]:
            if option["role"]!="assistant" or option["parent_id"]!=root["message_id"]:
                raise ValueError("Enlace de respuesta incoherente")
            if eligible(option) and normalized(option["text"])!=normalized(root["text"]):
                options.append(option)
        yield root,sorted(options,key=priority)


def distinct(options):
    return len({normalized(r["text"]) for r in options}) >= 2


def has_followup(options):
    for option in options:
        for turn in option["replies"]:
            if turn["parent_id"]!=option["message_id"] or turn["role"]!="prompter":
                raise ValueError("Enlace de seguimiento incoherente")
            if eligible(turn):
                return True
    return False


def select(available):
    used_authors, used_texts = set(),set()
    for root,opts in sorted(available,key=lambda pair:priority(pair[0])):
        author = root.get("user_id")
        if not author or author in used_authors or normalized(root["text"]) in used_texts:
            continue
        for a,b in itertools.combinations(opts,2):
            texts = {normalized(x["text"]) for x in (root,a,b)}
            authors = {r.get("user_id") for r in (root,a,b)}
            if len(texts)!=3 or len(authors)!=3 or not all(authors) or texts & used_texts:
                continue
            used_authors.add(author)
            used_texts.update(texts)
            yield (root,a,b)
            break


def summarize(available):
    return {
        "trees":len(available),
        "root_texts":len({normalized(r["text"]) for r,_ in available}),
        "root_authors":len({r["user_id"] for r,_ in available if r.get("user_id")}),
        "root_long":sum(len(r["text"].split())>=80 for r,_ in available),
        "with_followup":sum(has_followup(opts) for _,opts in available),
    }


def restrict(pairs):
    result = []
    for root,options in pairs:
        if bounded(root,4):
            keep = [o for o in options if bounded(o,8)]
            if distinct(keep):
                result.append((root,keep))
    return result


def inventory(trees):
    pairs = [(r,opts) for r,opts in rows(trees) if distinct(opts)]
    limited = restrict(pairs)
    triples = list(select(limited))
    authors = Counter(o["user_id"] for _,a,b in triples for o in (a,b))
    roots = {r["user_id"] for r,_,_ in triples}
    result = summarize([(r,[a,b]) for r,a,b in triples])
    result.update({
        "distinct_texts":len({normalized(x["text"]) for t in triples for x in t}),
        "reply_authors":len(authors),
        "repeat_reply_authors":sum(count>1 for count in authors.values()),
        "reply_authors_also_roots":len(roots & authors.keys()),
        "max_pairs_per_reply_author":max(authors.values(),default=0),
    })
    return {"two_replies":summarize(pairs),"bounded":summarize(limited),"disjoint_roots":result}


def stream(blob):
    if hashlib.sha256(blob).hexdigest()!=FILE_SHA:
        raise ValueError("Archivo de revisión inesperada")
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as stream:
        for line in stream:
            yield json.loads(line)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path)
    args = parser.parse_args()
    print(json.dumps(inventory(stream(read(args.archive, URL))),indent=2,sort_keys=True))
