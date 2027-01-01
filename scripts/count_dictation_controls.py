"""Inventario de fuentes auxiliares comprobadas en vivo el 2027-01-01.

Separa las tareas, las versiones de cada tarea, los textos y los hablantes.
Salida de recuentos solamente. No carga modelos, no decodifica audio ni envía
texto a servicios de evaluación.
"""
from __future__ import annotations

import argparse
from collections import Counter
import concurrent.futures
from contextlib import contextmanager
from hashlib import sha256
import json
import tempfile
from urllib.request import Request, urlopen

from scripts.count_public_banks import check


VOICE = "VoiceArena/Dictation_Dataset"
VOICE_REV = "ab671bb28d33defac2955fda2a588e75599a368b"
KANSO = "BuilderHelm/Kanso-Dictation-Bench-v1"
KANSO_REV = "f9aff97553f0db5152a8c2f4b3a07ac6c8f02bd1"
DOWIS = "maikezu/dowis"
DOWIS_REV = "b267bb14b1fbf6db7e0cc6fb3ac96c74205b3e18"


def public(repo, rev, filename):
    return f"https://huggingface.co/datasets/{repo}/resolve/{rev}/{filename}"


def read_block(url, start, size, total):
    check(0 < size < 250000 and 0 <= start <= total-size, "Rango de lectura inválido")
    end = start+size-1
    req = Request(url, headers={"Range": f"bytes={start}-{end}"})
    with urlopen(req, timeout=60) as response:
        check(response.status == 206 and response.headers["Content-Range"] == f"bytes {start}-{end}/{total}",
              "Rango no respetado")
        body = response.read(size+1)
    check(len(body) == size, "Bloque incompleto")
    return body


@contextmanager
def partial_parquet(url, n):
    from pyarrow.parquet import ParquetFile

    with urlopen(Request(url, headers={"Range": f"bytes=-{n}"}), timeout=60) as r:
        check(r.status == 206, "El servidor no respeta los rangos")
        size = int(r.headers["Content-Range"].split("/")[-1])
        tail = r.read(n+1)
        check(len(tail) == n and tail[-4:] == b"PAR1" and int.from_bytes(tail[-8:-4], "little")+8 <= n,
              "Pie de Parquet incompatible")
    with tempfile.TemporaryFile() as f:
        f.write(b"PAR1")
        f.seek(size-n)
        f.write(tail)
        f.seek(0)
        yield f, ParquetFile(f).metadata, size


def start_of(column):
    return column.dictionary_page_offset or column.data_page_offset


def read_voice():
    from pyarrow.parquet import ParquetFile

    url = public(VOICE, VOICE_REV, "data/test-00000-of-00001.parquet")
    digest = sha256()
    with partial_parquet(url, 9998) as (f, meta, size):
        check(size == 105738127, "Tamaño de Voice Arena inesperado")
        for i in range(meta.num_row_groups):
            rg = meta.row_group(i)
            check([rg.column(j).path_in_schema for j in range(2,8)] ==
                  ["id","spoken_text","intended_text","domain","audio_length_s","speaker_id"],
                  "Columnas de Voice Arena distintas")
            start = start_of(rg.column(2))
            new = read_block(url, start, start_of(rg.column(8))-start, size)
            digest.update(new)
            f.seek(start)
            f.write(new)
        check(digest.hexdigest() == "77662dad95d9f0a7f35e5a82e250008affaa345559913587af1041ae7e240019",
              "Columnas de Voice Arena incompatibles")
        f.seek(0)
        return ParquetFile(f).read(columns=["id","speaker_id","domain","spoken_text","intended_text"]).to_pylist()


def voice(rows):
    def describe(q):
        sizes = [len(t["spoken_text"].split()) for t in q]
        return {"rows": len(q), "ids": len({t["id"] for t in q}),
                "distinct_spoken": len({t["spoken_text"] for t in q}),
                "distinct_intended": len({t["intended_text"] for t in q}),
                "speakers": len({t["speaker_id"] for t in q}),
                "changed": sum(t["spoken_text"] != t["intended_text"] for t in q),
                "long_80": sum(s >= 80 for s in sizes), "max_words": max(sizes, default=0)}
    return {"all": describe(rows),
            "ai_or_code": describe([r for r in rows if r["domain"] in ("ai_prompt", "code")]),
            "ai": describe([r for r in rows if r["domain"] == "ai_prompt"]),
            "code": describe([r for r in rows if r["domain"] == "code"])}


def read_kanso():
    with urlopen(public(KANSO, KANSO_REV, "data/test.jsonl"), timeout=60) as r:
        body = r.read(2_000_000)
    check(sha256(body).hexdigest() == "11d50683b081248b84c37f09f3488c060634d3aac07fb1fc62db3a29cace1b2b",
          "Fichero de Kanso incompatible")
    return [json.loads(s) for s in body.splitlines() if s.strip()]


def kanso(rows):
    output = {}
    check(all(r["track"] in {"preservation","formatting"} for r in rows), "Pista de Kanso desconocida")
    for track in ("preservation", "formatting"):
        q = [r for r in rows if r["track"] == track]
        output[track] = {"rows": len(q), "distinct_inputs": len({r["input"] for r in q}),
                         "same": sum(r["input"] == r["reference"] for r in q),
                         "max_words": max((len(r["input"].split()) for r in q), default=0)}
    return output


def dowis_part(file):
    from pyarrow.parquet import ParquetFile

    url = public(DOWIS, DOWIS_REV, file)
    length = 16384
    with partial_parquet(url, length) as (f, meta, size):
        check(meta.num_row_groups == 1, "Fragmentación inesperada de DOWIS")
        rg = meta.row_group(0)
        check([rg.column(j).path_in_schema for j in (0,9,10,11)] ==
              ["text_prompt","language","task","prompt_type"] and start_of(rg.column(9)) >= size-length,
              "Columnas de DOWIS inválidas")
        names = ["language", "task", "prompt_type"]
        f.seek(0)
        rows = ParquetFile(f).read(columns=names).to_pylist()
        if any(r["language"] == "es" for r in rows):
            start = start_of(rg.column(0))
            check(start + rg.column(0).total_compressed_size <= start_of(rg.column(1)),
                  "Columna de texto solapada con la de audio")
            f.seek(start)
            f.write(read_block(url, start, rg.column(0).total_compressed_size, size))
            f.seek(0)
            rows = ParquetFile(f).read(columns=names+["text_prompt"]).to_pylist()
        return rows


def read_dowis():
    url = f"https://huggingface.co/api/datasets/{DOWIS}/revision/{DOWIS_REV}"
    with urlopen(url, timeout=60) as r:
        data = json.loads(r.read(1_000_000))
    files = sorted(v["rfilename"] for v in data["siblings"] if v["rfilename"].endswith(".parquet"))
    check(data["sha"] == DOWIS_REV and len(files) == 55, "Revisión de DOWIS distinta")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        return [r for part in executor.map(dowis_part, files) for r in part]


def dowis(rows):
    es = [r for r in rows if r["language"] == "es"]
    styles = Counter(r["prompt_type"] for r in es)
    tasks = Counter(r["task"] for r in es)
    return {"rows": len(rows), "languages": len({r["language"] for r in rows}),
            "tasks": len({r["task"] for r in rows}), "spanish": len(es),
            "spanish_styles": len(styles), "spanish_tasks": len(tasks),
            "spanish_min_per_task": min(tasks.values()),
            "spanish_distinct": len({r["text_prompt"] for r in es}),
            "spanish_max_words": max(len(r["text_prompt"].split()) for r in es)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dowis", action="store_true", help="Contar los 55 fragmentos de DOWIS")
    args = parser.parse_args()
    result = {"voice_arena": voice(read_voice()), "kanso": kanso(read_kanso())}
    if args.dowis:
        result["dowis"] = dowis(read_dowis())
    print(json.dumps(result, indent=2, sort_keys=True))
