"""ADR-016. Lector MLX con prefijo constante y bloques recuperables locales."""
from __future__ import annotations

import argparse
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import tempfile
import time

from src.eval.object_reader import Query, diagnose, messages, parse_one, read_batch, save
from src.eval.relations import LIMIT, READER_BATCH, Reading, summarize
from src.eval.spanish_bank import SEED, assignment, digest, manifest
from src.eval.spanish_calibration import load_bank

ROOT = Path(__file__).resolve().parents[2]
REVISION = "8b2b98c00a6b4d291155e4890773ca8f769aee53"
PREFIX_BLOCK = 20  # textos en dos pases, diez consultas por lote
WEIGHTS = {
    "model-00001-of-00002.safetensors": "a68b87558c6ef43f74c2bd63ce7e9092ceddc3101f3def0030774bae5f42aadd",
    "chat_template.jinja": "a4aee8afcf2e0711942cf848899be66016f8d14a889ff9ede07bca099c28f715",
    "config.json": "a96942cb6a8a1d3f1d17514d81a1925d04362a6a3233b389d13012211baaa9f8",
    "model-00002-of-00002.safetensors": "b0a770bf8469c7f3f18756a0e0283f1c1174344a83e059a4e483f6af4907352d",
    "model.safetensors.index.json": "dd023913fb87cfdae27fb11dcf695117c925833796ccac3c64117d6652d8ff1e",
    "preprocessor_config.json": "27225450ac9c6529872ee1924fcb0962ff5634834f817040f444118116f4e516",
    "processor_config.json": "14932921ca485d458a04dafd8069fbb0a4505622a48208d19ed247115801385b",
    "tokenizer.json": "87a7830d63fcf43bf241c3c5242e96e62dd3fdc29224ca26fed8ea333db72de4",
    "tokenizer_config.json": "e98f1901ac6f0adff67b1d540bfa0c36ac1a0cf59eb72ed78146ef89aafa1182",
    "video_preprocessor_config.json": "7768af27c1fafa9cc9011c1dc20067e03f8915e03b63504550e11d5066986d13",
    "vocab.json": "ce99b4cb2983d118806ce0a8b777a35b093e2000a503ebde25853284c9dfa003",
}


def file_digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify_files(root):
    if {p.name for p in root.iterdir()} != WEIGHTS.keys():
        raise ValueError("El conjunto de archivos del lector no es el previsto")
    for name, sha in WEIGHTS.items():
        if file_digest(root / name) != sha:
            raise ValueError("Peso, plantilla o configuración incorrectos")
    if version("mlx-lm") != "0.32.2" or version("mlx") != "0.33.0":
        raise RuntimeError("Versión de motor diferente de ADR-016")


def controls():
    return [Query(f"Para {name} hacen falta {i+1} {item}. " + verb + f"ordenar la ficha de {name}.",
                  name, item, "ordenar")
            for i, (name,item,verb) in enumerate([
                ("Prisma","piezas","Puedes "), ("Ocaso","cuentas","No puedes "),
                ("Aguamarina","libros","Puedes "), ("Trébol","estuches","No puedes "),
                ("Ladera","faroles","Puedes "), ("Patio","mantas","Puedes "),
                ("Jazmín","tazas","No puedes "), ("Celeste","focos","Puedes "),
                ("Nube","anillas","No puedes "), ("Chopo","tapetes","No puedes ")])]


def common_prefix(rows):
    if len(rows) < 2:
        raise ValueError("Se necesitan varios mensajes de control")
    i = 0
    for col in zip(*rows):
        if len(set(col)) > 1:
            break
        i += 1
    if not i or i == min(map(len,rows)):
        raise ValueError("No hay separación entre el prefijo y las consultas")
    # Dejar también en la parte variable los tokens inmediatamente anteriores al nombre.
    return rows[0][:max(1,i-4)]


class LocalReader:
    def __init__(self, path):
        verify_files(path)
        import mlx.core as mx
        from mlx_lm import load
        from mlx_lm.models.cache import make_prompt_cache

        mx.random.seed(SEED)
        mx.set_cache_limit(512 * 1024**2)
        self.model, self.tok = load(str(path), trust_remote_code=False)
        end = self.tok.encode("<|im_end|>", add_special_tokens=False)
        if len(end) != 1 or end[0] not in self.tok.eos_token_ids:
            raise ValueError("El token de fin de turno no detendría la generación")
        self.prefix = common_prefix([self.encode(q) for q in controls()])
        self.base = make_prompt_cache(self.model)
        self.model(mx.array([self.prefix]), cache=self.base)
        mx.eval([c.state for c in self.base])

    def encode(self, q):
        prompt = self.tok.apply_chat_template(messages(q), tokenize=False, add_generation_prompt=True,
                                               enable_thinking=False) + "["
        ids = self.tok.encode(prompt, add_special_tokens=False)
        if not ids or len(ids) > 4096 or self.tok.decode(ids, skip_special_tokens=False) != prompt:
            raise ValueError("Pérdida de texto o longitud de entrada fuera de protocolo")
        return ids

    def batch(self, queries, use_prefix=True):
        from mlx_lm.generate import batch_generate
        if not 0 < len(queries) <= READER_BATCH:
            raise ValueError("Lote inválido")
        ids = [self.encode(q) for q in queries]
        caches = None
        if use_prefix:
            n = len(self.prefix)
            if not all(row[:n] == self.prefix and len(row)>n for row in ids):
                raise ValueError("El prefijo no es común a todas las consultas")
            ids = [row[n:] for row in ids]
            # Las clases de caché crean una nueva matriz al formar el lote.
            caches = [[type(c).from_state(c.state,c.meta_state) for c in self.base] for _ in queries]
        out = batch_generate(self.model, self.tok, ids, prompt_caches=caches,
                             prefill_batch_size=READER_BATCH, completion_batch_size=READER_BATCH,
                             prefill_step_size=256, max_tokens=LIMIT, return_token_ids=True)
        return [Reading(parse_one("[" + result.strip()), len(tokens) >= LIMIT-1)
                for result, tokens in zip(out.texts, out.token_ids, strict=True)]

    def check(self):
        queries = controls()
        plain = self.batch(queries, False)
        cached = self.batch(queries)
        back = self.batch(queries[::-1])[::-1]
        if len(plain)!=len(queries) or any(t.value is None or t.capped for t in plain):
            raise ValueError("Respuesta técnica sin analizar")
        if plain != cached or cached != back:
            raise ValueError("Cambio en las lecturas técnicas con prefijo o inversión")
        print("[PASS] technical",len(queries),"x 3, prefix",len(self.prefix),flush=True)

    def predict(self, queries):
        return [r for i in range(0,len(queries),READER_BATCH)
                for r in self.batch(queries[i:i+READER_BATCH])]


def key_for(design, jobs, files=()):
    code = ["local_reader","object_reader","relations","spanish_calibration","spanish_bank"]
    paths = [Path(__file__).with_name(k+".py") for k in code] + list(files)
    return digest([REVISION,WEIGHTS,design,jobs,[file_digest(p) for p in paths],PREFIX_BLOCK])


def ensure_private(path):
    if not path.resolve().is_relative_to((ROOT/".local").resolve()):
        raise ValueError("Los bloques locales requieren un directorio ignorado")


def write_block(path, key, offset, readings):
    values = [[r.value, r.capped] for r in readings]
    payload = [key,offset,values]
    with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,delete=False) as f:
        json.dump([digest(payload),payload],f,allow_nan=False)
    os.replace(f.name,path)


def read_block(path, key, offset, n):
    check, payload = json.loads(path.read_text())
    if check!=digest(payload) or payload[:2]!=[key,offset] or len(payload[2])!=n:
        raise ValueError("Bloque ajeno o incompleto")
    result = []
    for value, capped in payload[2]:
        if type(capped) is not bool or (value is not None and
            (type(value) is not list or len(value)!=4 or
             any(parse_one(json.dumps(value[i:i+2])) is None for i in (0,2)))):
            raise ValueError("Lectura local inválida")
        result.append(Reading(tuple(value) if value is not None else None,capped))
    return result


def collect_blocks(groups, jobs, key, folder, predict=None, progress=True):
    ensure_private(folder)
    folder.mkdir(exist_ok=True,parents=True)
    done = {}
    start = time.monotonic()
    resumed = 0
    for offset in range(0,len(jobs),PREFIX_BLOCK):
        chunk = jobs[offset:offset+PREFIX_BLOCK]
        path = folder / f"{offset:06d}.state"
        if not path.exists():
            if predict is None:
                raise ValueError("Falta un bloque completo")
            requests = [(groups[i][k].case.scene,groups[i][k].text,rev) for _,i,k,rev in chunk]
            readings = read_batch(requests,predict)
            write_block(path,key,offset,readings)
        else:
            resumed += len(chunk)
        block = read_block(path,key,offset,len(chunk))
        for (r,i,k,_), value in zip(chunk,block,strict=True):
            if (r,i,k) in done:
                raise ValueError("Duplicación")
            done[r,i,k] = value
        if progress:
            print("[PASS] presentations",len(done),"/",len(jobs),"restored",resumed,
                  "seconds",round(time.monotonic()-start),flush=True)
    return done


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--technical",action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    ensure_private(args.out)
    if args.out.suffix!=".json" or args.technical and args.verify:
        parser.error("Argumentos incompatibles")
    if not args.verify and (not args.weights or args.out.exists() or args.out.with_suffix(".review").exists()):
        parser.error("Indicar pesos y una salida nueva")
    os.environ["HF_HUB_OFFLINE"]="1"
    reader = None
    if not args.verify:
        reader = LocalReader(args.weights)
        reader.check()
        if args.technical:
            return
    groups = load_bank()
    jobs = list(assignment(groups))
    key = key_for(manifest(groups),jobs)
    values = collect_blocks(groups,jobs,key,args.out.with_suffix(".blocks"),
                            reader.predict if reader else None,progress=not args.verify)
    base, review = summarize(groups,values,"reader")
    report = diagnose(groups,values,base)
    if args.verify:
        if (json.loads(args.out.read_text())!=report or
            args.out.with_suffix(".review").read_text().strip()!=review):
            raise ValueError("Resultado incompatible con los bloques")
    else:
        save(args.out,report,review)
    print("[DONE] verified" if args.verify else "[DONE] local",len(values),flush=True)


if __name__ == "__main__":
    main()
