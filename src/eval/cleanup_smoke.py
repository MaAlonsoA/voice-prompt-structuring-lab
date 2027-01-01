"""ADR-009. Prueba funcional con datos numéricos ficticios y pesos locales verificados."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import gc
import hashlib
import json
from pathlib import Path
import random
import re

from src.structurer.baselines import build_muesli_v15_prompt

VERSIONS = ("v15", "v16")
LANGS = ("es", "en")
FORMS = ("clean", "within", "across", "mention")
LIMIT = 1024
CHECKSUMS = {
    "v15": {
        "config.json": "76ad7a8f5534b0a2dbc117db89f4dc24f4ab3bc75b914d32734d81ecfce1d83c",
        "tokenizer.json": "a5cd9732badce41de57e6efce8302930ded1c1188c5f81feb2bd6c24c4a1941f",
        "model.safetensors": "7ae1a3261d495681a1d0fda4eba92f478d0f72890a97fc98f9fbd4c23a0bd57c",
    },
    "v16": {
        "config.json": "37c1a5532332a0ce2b8cc75cbdfa75d00cfed3302fffdc23683dce8a063b2789",
        "tokenizer.json": "c1e82b1ddcaee4ec56a6f172c9071a3b59e02be68056e144b6e2ae16524933eb",
        "model.safetensors": "96255ed8fdfd3f43e26a06072a8535a0b02b82b4f2a77122c0a43a8af40d4007",
    },
}
# Verbo y dos sustantivos en español. La misma situación en inglés.
SCENES = (
    ("Reserva","sillas","mesas","Reserve","chairs","tables"),
    ("Prepara","tazas","platos","Prepare","cups","plates"),
    ("Cuenta","árboles","arbustos","Count","trees","bushes"),
    ("Dibuja","círculos","triángulos","Draw","circles","triangles"),
    ("Imprime","carteles","folletos","Print","posters","leaflets"),
    ("Compra","lápices","cuadernos","Buy","pencils","notebooks"),
    ("Etiqueta","cajas","sobres","Label","boxes","envelopes"),
    ("Ordena","libros","revistas","Arrange","books","magazines"),
    ("Fotografía","flores","pájaros","Photograph","flowers","birds"),
    ("Clasifica","mapas","láminas","Classify","maps","prints"),
    ("Selecciona","páginas","figuras","Select","pages","figures"),
    ("Recorta","estrellas","lunas","Cut out","stars","moons"),
)


@dataclass(frozen=True)
class Stimulus:
    scene: int
    direction: int
    language: str
    form: str
    current: int
    previous: int
    other: int
    text: str

    @property
    def target(self):
        return (self.current, self.other) + ((self.previous,) if self.form == "mention" else ())


def cases():
    rows = []
    for i, scene in enumerate(SCENES):
        other = 74+i
        for direction in (0,1):
            previous, current = (17+i, 46+i)[::-1 if direction else 1]
            for lang in LANGS:
                es = lang == "es"
                verb, a, b = scene[:3] if es else scene[3:]
                conjunction = "y" if es else "and"
                final = f"{verb} {current} {a} {conjunction} {other} {b}."
                start = f"{verb} {previous} {a}"
                repair = "no, espera" if es else "wait, no"
                history = "Anota también que antes eran" if es else "Also note that the previous count was"
                expressions = {
                    "clean":final,
                    "within":f"{start}, {repair}, {final.lower()}",
                    "across":f"{start}. {repair.capitalize()}, {final.lower()}",
                    "mention":f"{final} {history} {previous} {a}.",
                }
                for form, text in expressions.items():
                    rows.append(Stimulus(i,direction,lang,form,current,previous,other,text))
    return rows


def schedule(rows):
    # La mitad de cada bloque comienza por cada modelo. Repetir invirtiendo el orden.
    rng = random.Random(42)
    half = [[],[]]
    for lang in LANGS:
        for form in FORMS:
            ids = [i for i,s in enumerate(rows) if s.language == lang and s.form == form]
            if len(ids) % 2:
                raise ValueError("Bloque impar")
            rng.shuffle(ids)
            for k, idx in enumerate(ids):
                half[k%2].append(idx)
    for repeat in (0,1):
        for group, indices in enumerate(half):
            seq = list(indices)
            rng.shuffle(seq)
            for version in (VERSIONS[::-1] if group ^ repeat else VERSIONS):
                yield repeat, version, seq


def digits(text):
    return tuple(int(k) for k in re.findall(r"(?<!\w)(?<!\d[.,])\d+(?!\w|[.,]\d)", text))


def measure(row, output, capped):
    found = digits(output)
    return {
        "ordered":int(found == row.target), "current":int(row.current in found),
        "other":int(row.other in found), "previous":int(row.previous in found),
        "foreign":int(bool(set(found)-{row.current, row.other, row.previous})),
        "previous_without_current":int(row.previous in found and row.current not in found),
        "exact":int(output == row.text), "empty":int(not output.strip()), "limit":int(capped),
    }


def cells(a, b):
    if not a or len(a) != len(b):
        raise ValueError("Celdas desalineadas")
    counts = Counter(zip(a,b))
    return {"n":len(a), "both":counts[1,1], "neither":counts[0,0],
            "a_only":counts[1,0], "b_only":counts[0,1]}


def aggregate(rows, values, n_tokens):
    results = {"n":len(rows), "versions":{}, "paired":{}}
    index = {(r.scene,r.direction,r.language,r.form):i for i,r in enumerate(rows)}
    if len(index) != len(rows):
        raise ValueError("Combinación repetida")
    for version in VERSIONS:
        scores = []
        out = {}
        for i, row in enumerate(rows):
            repeats = [values[version, j, i] for j in (0,1)]
            first, second = [measure(row, *record) for record in repeats]
            first["output_unstable"] = int(repeats[0] != repeats[1])
            first["ordered_unstable"] = int(first["ordered"] != second["ordered"])
            first["ordered_both"] = first["ordered"] * second["ordered"]
            first["input_tokens"] = n_tokens[version, i]
            first["limit_any"] = int(first["limit"] or second["limit"])
            first["empty_any"] = int(first["empty"] or second["empty"])
            scores.append(first)
        for lang in LANGS:
            out[lang] = {}
            for form in FORMS:
                ids = [i for i,r in enumerate(rows) if r.language == lang and r.form == form]
                d = {k:sum(scores[i][k] for i in ids) for k in scores[0]}
                d["n"] = len(ids)
                d["families_both_directions"] = sum(
                    all(scores[index[s,dr,lang,form]]["ordered_both"] for dr in (0,1))
                    for s in sorted({rows[i].scene for i in ids}))
                out[lang][form] = d
        results["versions"][version] = out
    def flags(version,lang,form):
        return [min(measure(rows[i],*values[version,j,i])["ordered"] for j in (0,1))
                for i,r in enumerate(rows) if r.language == lang and r.form == form]
    for version in VERSIONS:
        results["paired"][version] = {
            "by_language":{form:cells(flags(version,"en",form),flags(version,"es",form)) for form in FORMS},
            "by_form":{lang:{
                "clean_within":cells(flags(version,lang,"clean"),flags(version,lang,"within")),
                "clean_across":cells(flags(version,lang,"clean"),flags(version,lang,"across")),
                "within_across":cells(flags(version,lang,"within"),flags(version,lang,"across")),
            } for lang in LANGS},
        }
    results["paired"]["by_version"] = {lang:{form:cells(flags("v15",lang,form), flags("v16",lang,form))
                                               for form in FORMS} for lang in LANGS}
    return results


def verify_files(root, ver):
    for name, expected in CHECKSUMS[ver].items():
        with (root/name).open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        if checksum != expected:
            raise ValueError(f"Revisión inesperada de {ver} en {name}")
    conf = json.loads((root/"config.json").read_text())
    if (conf["model_type"] != "qwen3_5_text" or conf["vocab_size"] != {"v15":248320, "v16":65536}[ver]
            or conf["quantization"] != {"group_size":64, "bits":8, "mode":"affine"}):
        raise ValueError("Configuración incompatible")
    return conf


def turn_end(encode, model_eos):
    # En ambos ficheros de pesos, eos_token_id designa fin de documento.
    # La ficha y tokenizer_config.json especifican fin de turno para la respuesta.
    end = encode("<|im_end|>")
    start = encode("<|im_start|>")
    if (len(start) != 1 or len(end) != 1 or encode("<|endoftext|>") != [model_eos]
            or len({start[0], end[0], model_eos}) != 3):
        raise ValueError("Tokens de plantilla incompatibles")
    return end[0]


def tokenize(root, version, rows):
    from tokenizers import Tokenizer
    conf = verify_files(root, version)
    tok = Tokenizer.from_file(str(root/"tokenizer.json"))
    encode = lambda s: tok.encode(s, add_special_tokens=False).ids
    eos = turn_end(encode, conf["eos_token_id"])
    n_tokens, prompts = [], []
    for row in rows:
        prompt = build_muesli_v15_prompt(row.text)
        raw, rendered = encode(row.text), encode(prompt)
        for txt, ids in ((row.text,raw),(prompt,rendered)):
            if tok.decode(ids, skip_special_tokens=False) != txt or max(ids) >= conf["vocab_size"]:
                raise ValueError("El tokenizador altera el estímulo o la plantilla")
        n_tokens.append(len(raw))
        prompts.append(rendered)
    return tok,eos,n_tokens,prompts


def run(paths, dest):
    import mlx.core as mx
    from mlx_lm.generate import generate_step
    from mlx_lm.models.qwen3_5 import TextModel, TextModelArgs
    from mlx_lm.utils import load_model

    rows = cases()
    values, n_tokens = {}, {}
    encoded = {}
    for ver in VERSIONS:
        encoded[ver] = tokenize(paths[ver], ver, rows)
        n_tokens.update({(ver, i):n for i,n in enumerate(encoded[ver][2])})
        print("[PASS]", ver, "roundtrip",len(rows), flush=True)
    for step, (repeat,ver,indices) in enumerate(schedule(rows),1):
        print("[STAGE]",step,ver,repeat,len(indices),flush=True)
        tok,eos,_,prompts = encoded[ver]
        model, config = load_model(paths[ver], strict=True, get_model_classes=lambda config:(TextModel, TextModelArgs))
        if model.args.vocab_size != config["vocab_size"] or len(model.layers) != 24:
            raise ValueError("Estructura del modelo inesperada")
        for idx in indices:
            if (ver,repeat,idx) in values:
                raise ValueError("Repetición duplicada")
            generated = []
            ended = False
            for token, _ in generate_step(mx.array(prompts[idx]), model, max_tokens=LIMIT,
                                          sampler=lambda logits:mx.argmax(logits,axis=-1)):
                if int(token) == eos:
                    ended = True
                    break
                generated.append(int(token))
            text = tok.decode(generated, skip_special_tokens=False)
            values[ver,repeat,idx] = (text,not ended)
        del model
        gc.collect()
        mx.clear_cache()
    result = aggregate(rows, values, n_tokens)
    dest.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print("[DONE]",len(rows),len(values),flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for v in VERSIONS:
        parser.add_argument("--"+v, type=Path, required=True)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    roots = {v:getattr(args,v) for v in VERSIONS}
    if args.out.exists() or any(args.out.resolve().is_relative_to(p.resolve()) for p in roots.values()):
        parser.error("Se requiere una salida nueva fuera de los pesos")
    run(roots,args.out)
