"""Cuenta preguntas, seguimientos y grupos del ZIP público de CANARD sin extraer archivos."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

RELEASE_SHA256 = "ec5fa4c580b5b3759401d691d6035fdc5caf5c481d4a735410e86b8664288110"


def inventory(archive: Path) -> dict[str, dict[str, int]]:
    if hashlib.sha256(archive.read_bytes()).hexdigest() != RELEASE_SHA256:
        raise ValueError("El archivo difiere de la versión consultada el 2027-01-01")
    stats = {}
    all_rows = []
    with ZipFile(archive) as z:
        for split in ("train", "dev", "test", "total"):
            if split != "total":
                rows = json.loads(z.read(f"CANARD_Release/{split}.json"))
                all_rows.extend(rows)
            else:
                rows = all_rows
            followups = [x for x in rows if int(x["Question_no"]) > 1]
            stats[split] = {
                "questions": len(rows),
                "followups": len(followups),
                "dialogues_with_followups": len({x["QuAC_dialog_id"] for x in followups}),
                "distinct_article_titles": len({x["History"][0] for x in followups}),
            }
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    print(json.dumps(inventory(parser.parse_args().archive), indent=2))
