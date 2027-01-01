"""Inventario descriptivo reproducible de fuentes públicas. No realiza inferencia.

Las descargas se mantienen en memoria y no se publican datos por fila.
Se comprueban las revisiones consultadas el 2027-01-01. Audio MultiChallenge
solo requiere el pie de Parquet y las columnas id y axis, sin audios.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
import urllib.request

DATA = {
    "multiif": ("facebook/Multi-IF", "0ab97ce0b45c7f57772e8ba2ac1616f4b00bd3aa",
                "multiIF_20241018.csv", "6c588af031fe67b17c535b9ba0ccc14a1b9d77b4faf88c294f83aaa5a3000018"),
    "ifeval": ("google/IFEval", "966cd89545d6b6acfd7638bc708b98261ca58e84", "ifeval_input_data.jsonl",
               "6a85310ca8ce15eff755aa08a3a4ff931c7e273e7515ebb3c492ea85fd8288f2"),
    "recap": ("megagonlabs/recap", "0a4bbdeb13e68b0bd2d38bbebdef8165e7ba3954", "recap.json",
              "65466c238b401d7e78a7bab3ce7f8c74607c509fad63ab46a266f4cd6482cbd4"),
    "audiomc": ("ScaleAI/audiomc", "90ea11040fd05f41cf433b90f97ada45d847c500",
                "data/test-00000-of-00001.parquet", None),
}
AUDIO_SIZE = 5_283_214_702
FOOTER_SIZE = 689_361
FOOTER_SHA = "8c23a1228a0f99b642ef01356c5abed8f98ad059336decdcc1929c0dd599d72e"
COLUMN_SHA = "55a96b1db085d2e394c2ca039ccbb85fa7f666564ecd4178e1643b7f206ad696"


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def url(key):
    repo, rev, filename, _ = DATA[key]
    return f"https://huggingface.co/datasets/{repo}/resolve/{rev}/{filename}"


def download(key):
    with urllib.request.urlopen(url(key), timeout=60) as r:
        content = r.read(10_000_000)
    check(sha256(content).hexdigest() == DATA[key][3], "Fichero público distinto de la revisión fijada")
    return content.decode("utf-8-sig")


def parse_ifeval(source):
    rows = [json.loads(s) for s in source.splitlines() if s.strip()]
    index = {str(r["key"]): r for r in rows}
    check(len(index) == len(rows), "Clave repetida en IFEval")
    return index


def multi_if(source, index):
    rows = list(csv.DictReader(io.StringIO(source, newline="")))
    english = [r for r in rows if r["language"] == "English"]
    spanish = [r for r in rows if r["language"] == "Spanish"]
    family = lambda r: r["key"].split(":")[0]
    version = lambda r: r["key"].rsplit(":", 1)[0]
    prompt = lambda r, k: json.loads(r[f"turn_{k}_prompt"])["content"]
    check(len({r["key"] for r in rows}) == len(rows), "Clave duplicada en Multi-IF")
    check(all(family(r) in index for r in rows), "No se puede asociar la clave a IFEval")
    for group in (english, spanish):
        check(all(json.loads(r["turn_1_instruction_id_list"]) == index[family(r)]["instruction_id_list"]
                  for r in group), "Instrucciones iniciales incompatibles")
    en_versions = {version(r) for r in english}
    es_versions = {version(r) for r in spanish}
    exact = [tuple(prompt(r, k) for k in (1, 2, 3)) for r in spanish]
    es_counts = Counter(family(r) for r in spanish)
    return {
        "rows": len(rows), "languages": len({r["language"] for r in rows}),
        "ifeval_keys": len({family(r) for r in rows}),
        "missing_last_turn": sum(not r["turn_3_prompt"] for r in rows),
        "english_rows": len(english),
        "english_exact_first": sum(prompt(r, 1) == index[family(r)]["prompt"] for r in english),
        "spanish_rows": len(spanish), "spanish_distinct_dialogues": len(set(exact)),
        "spanish_distinct_first": len({seq[0] for seq in exact}),
        "spanish_with_english_version": len(es_versions & en_versions),
        "spanish_ifeval_keys": len(es_counts),
        "spanish_keys_repeated": sum(v > 1 for v in es_counts.values()),
        "spanish_long_first": sum(len(a.split()) >= 80 for a, _, _ in exact),
        "spanish_long_followups": sum(len(s.split()) >= 80 for seq in exact for s in seq[1:]),
    }, es_counts


def overlap(index, spanish_counts, bench):
    """Solo busca los dos orígenes públicos de IFEval. Nunca exporta claves individuales."""
    canonical = {v["prompt"].strip(): key for key, v in index.items()}
    check(len(canonical) == len(index), "Colisión entre enunciados de IFEval")
    ids = set()
    for split, src, n in (("primary", "ifeval_injected_repair", 20), ("clean_ctrl", "ifeval_clean", 15)):
        group = [r for r in bench[split] if r["source"] == src]
        check(len(group) == n, "Tamaño de IFEval distinto del piloto")
        for r in group:
            txt = r["reference_clean"] if split == "primary" else r["raw_text"]
            check(txt.strip() in canonical, "Instrucción original sin resolver")
            ids.add(canonical[txt.strip()])
    shared = ids & set(spanish_counts)
    return {"pilot_ifeval_keys": len(ids), "shared_keys": len(shared),
            "shared_rows": sum(spanish_counts[k] for k in shared),
            "unseen_keys": len(spanish_counts) - len(shared),
            "unseen_rows": sum(v for k, v in spanish_counts.items() if k not in shared)}


def recap(source):
    rows = json.loads(source)
    lengths = Counter(r["conv_len"] for r in rows)
    intents = Counter(r["intent_category"] for r in rows)
    topics = Counter(r["topic"] for r in rows)
    return {"rows": len(rows), "ids": len({r["conv_id"] for r in rows}),
            "dialogues": len({json.dumps(r["conversation"], sort_keys=True) for r in rows}),
            "lengths": len(lengths), "min_per_length": min(lengths.values()),
            "categories": len(intents), "min_per_category": min(intents.values()),
            "topics": len(topics), "min_per_topic": min(topics.values())}


def audio_range(start, n):
    check(0 < n <= FOOTER_SIZE and 0 <= start <= AUDIO_SIZE-n, "Rango inesperado")
    end = start + n - 1
    req = urllib.request.Request(url("audiomc"), headers={"Range": f"bytes={start}-{end}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        check(r.status == 206 and r.headers["Content-Range"] == f"bytes {start}-{end}/{AUDIO_SIZE}",
              "El servidor no respeta los rangos")
        data = r.read(n+1)
    check(len(data) == n, "Rango incompleto")
    return data


def audio_counts(read_range=audio_range):
    import pyarrow as pa
    import pyarrow.parquet as pq

    footer = read_range(AUDIO_SIZE-FOOTER_SIZE, FOOTER_SIZE)
    check(sha256(footer).hexdigest() == FOOTER_SHA, "Pie de Parquet diferente")
    meta = pq.ParquetFile(pa.BufferReader(b"PAR1" + footer)).metadata
    digest = sha256()
    # Fichero disperso. Los huecos ocupados por audio en el original quedan vacíos.
    with tempfile.TemporaryFile() as f:
        f.write(b"PAR1")
        f.seek(AUDIO_SIZE-FOOTER_SIZE)
        f.write(footer)
        for group in range(meta.num_row_groups):
            rg = meta.row_group(group)
            columns = [rg.column(k) for k in (0, 1)]
            check([c.path_in_schema for c in columns] == ["id", "axis"], "Columnas inesperadas")
            start = columns[0].dictionary_page_offset or columns[0].data_page_offset
            length = sum(c.total_compressed_size for c in columns)
            check(start+length == (rg.column(2).dictionary_page_offset or rg.column(2).data_page_offset),
                  "Columnas no contiguas")
            data = read_range(start, length)
            digest.update(data)
            f.seek(start)
            f.write(data)
        check(digest.hexdigest() == COLUMN_SHA, "Contenido de columnas inesperado")
        f.seek(0)
        rows = pq.ParquetFile(f).read(columns=["id", "axis"]).to_pylist()
    axes = Counter(r["axis"] for r in rows)
    check(set(axes) == {"VOICE_EDITING", "INFERENCE_MEMORY", "INSTRUCTION_RETENTION", "SELF_COHERENCE"},
          "Categorías de audio inesperadas")
    return {"rows": len(rows), "ids": len({r["id"] for r in rows}), **axes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audio", action="store_true", help="Leer solo índices y categorías. Requiere pyarrow")
    parser.add_argument("--pilot-cache", type=Path, help="En el nodo del piloto, contar tareas compartidas")
    args = parser.parse_args()
    index = parse_ifeval(download("ifeval"))
    report, counts = multi_if(download("multiif"), index)
    results = {"multiif": report, "recap": recap(download("recap"))}
    if args.audio:
        results["audiomc"] = audio_counts()
    if args.pilot_cache:
        bench = json.loads((args.pilot_cache/"gate1_bench_frozen_v2.json").read_text(encoding="utf-8"))
        results["overlap"] = overlap(index, counts, bench)
    print(json.dumps(results, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
