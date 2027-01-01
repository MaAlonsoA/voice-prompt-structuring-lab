#!/usr/bin/env python3
"""Auditoria aseptica y de integridad para repositorio publico.

Capas implementadas:
1. Rutas prohibidas (datos privados, audios, JSONL fuera de data/public_samples/).
2. Filtro criptografico Zero-Knowledge mediante hashes SHA-256 normalizados
   (evita exponer terminos protegidos en texto plano dentro del codigo publico).
   Admite extensiones locales opcionales via .privacy-denylist.local (ignorada por Git).
3. Patrones estructurales (rutas locales absolutas, URLs privadas de nube/notebooks,
   correos personales fuera de noreply, tokens/API keys y claves de transcripcion cruda).
4. Validacion sintactica (numero homogeneo de columnas) en registry/*.csv.

Uso:
  python3 scripts/aseptic_audit.py --staged
  python3 scripts/aseptic_audit.py --working-tree
  python3 scripts/aseptic_audit.py --all-history
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import pathlib
import re
import subprocess
import sys
import unicodedata

# Hashes SHA-256 irreversibles (ASCII minusculas sin tildes) de tokens protegidos.
FORBIDDEN_TOKEN_SHA256 = frozenset({
    "013af2cc396c2c9e8694037d7ef7a4b5a38a46d401e98574e8c33922f223fd96",
    "0b4f8a86a57ea69c2bb613a2a6acaa92122c3d9449e792c9ac49cac3b415ac1b",
    "0eeed8be08203f7ebaf451251f43cae9ec235f529f25ad3ff3dc56d9bec3de0a",
    "12d8fcf8073c0cfc0466a909f7b23ac2987b6cbd1aad960a12505338005ecfc2",
    "148105cf2961e921dc9f9725e53709833ffa02cc5428fc816d39f65e9f3e9ecd",
    "21461b4344b18a3cebc4c77a413cd730b6d7d1546ac12225116d51f3619f3a03",
    "394334e779d3e61f00335be74c0d3b918e2514507e5aac87427e39007101e790",
    "43f1efecd33031b0ccd142b1c5cccc44ea19ad3e7a947965c5b0c16a632b5d7b",
    "4865181440aeffbd0e7281f376608d58690e4bcd275a148ffc8f3699ee91ebd3",
    "5aeb752bccfa3c5fc95719da5cc2bff24a05df68123c20a0bb7d5a378c620f49",
    "750c8b0b73f3649d6c07f5944ec9a4b385f538bea27bc32cc8e0b16c64b3fefa",
    "820ca2391fa01b35d05571d6379ac0003e10c1d4e3851589330ba232fe447364",
    "84aa004b15b8bf1a764fc285e04d92c7d9414288d654cc1ca97de0394c5a5a8c",
    "9b26c65fe33bf161eea7edd9f1e361783a2ee985b8d5036ddc5b6029f957cd0d",
    "a1ae1fdac2cbf0e3dea024f50366100e1f624a485e6aaa6880e42c86e52bfe0a",
    "a3c73c45038aa509928f211d1c44f40b413f31a96413939015d19372b2327ff8",
    "b53fd2a5e757a97ced3d59c11e56f30f793b725e36a30f478d575ff41f340c0d",
    "be1d268ef2f7d989152a436e2edd5952db8321a01fdb36e4b3ef15744913fd31",
    "c0b78d88cf54ba75613dae681d93ce1dc6a18214a9fac7acbdabbfa1a7f54740",
    "c63e6b5a1ca524d98c816fac4a46a5f5d3d48074fac1f1532aa94b95ac95e0e2",
    "d229eb99320fa360da14a8a80e4d35feb9533dda0a289749f7fe61d07942f48e",
    "e7c7256b6964f2264c4565108915bf4a04802d1701336dc5f64b3b1be413ed17",
    "e853b4e183ed08708fa41b2f88448464fcfd3b5e1b60d5ab5be260189df707b0",
    "e9857a766edb70e57e765c050c7ae465d8ae5506c7eb0f180c052a4a59ae0b87",
    "eb1733f83bf22eb8988dd28234a86e80a3edbecea97073e35d44cd2701476b1f",
    "edc42c2d1067abbd579cea8ed719c721bb5ee80305c9ea3efebb024d74fa7b0e",
    "f7077246c67bf5f92571ee9c8302ee15dc811700794923033db35f8ccbb5dd73"
})

FORBIDDEN_PATH_PREFIXES = (
    ".local/",
    "data/private/",
    "data/raw_private/",
    "data/local/",
)

FORBIDDEN_EXTENSIONS = (
    ".wav", ".mp3", ".m4a", ".ogg", ".flac", ".opus",
    ".pem", ".key", ".env", ".review", ".state", ".state.tmp",
)

FORBIDDEN_FILENAMES = (
    ".env",
    ".privacy-denylist.local",
)

ALLOWED_EMAIL_DOMAINS = (
    "users.noreply.github.com",
    "example.com",
)

# Regex construidos por concatenacion para evitar falsos positivos al auto-escanearse.
STRUCTURAL_PATTERNS = [
    ("BLIND_REVIEW_CODE", re.compile(r"ES1-[A-F0-9]{10}-[ED?]{30}", re.IGNORECASE)),
    ("LOCAL_ABS_PATH", re.compile(r"/" + r"(?:Users|home)/" + r"[A-Za-z0-9._-]+")),
    ("WIN_USER_PATH", re.compile(r"[A-Za-z]:" + r"\\" + r"Users" + r"\\" + r"[A-Za-z0-9._-]+")),
    ("WSL_USER_PATH", re.compile(r"/mnt/[a-z]/" + r"Users/" + r"[A-Za-z0-9._-]+")),
    ("PRIVATE_COLAB_URL", re.compile(r"colab\.research\." + r"google\.com/drive/" + r"[A-Za-z0-9_-]+")),
    ("PRIVATE_DRIVE_URL", re.compile(r"drive\." + r"google\.com/file/" + r"[A-Za-z0-9_-]+")),
    ("GITHUB_TOKEN", re.compile(r"gh" + r"[pousr]_" + r"[A-Za-z0-9_]{20,}")),
    ("OPENAI_STYLE_KEY", re.compile(r"sk" + r"-" + r"[A-Za-z0-9_-]{20,}")),
    ("HF_TOKEN", re.compile(r"hf" + r"_" + r"[A-Za-z0-9]{20,}")),
    ("GOOGLE_API_KEY", re.compile(r"AI" + r"za" + r"[0-9A-Za-z_-]{30,}")),
    ("RAW_TRANSCRIPT_KEY", re.compile(r'"(?:' + r'raw_transcript|user_audio_path|private_dictation' + r')"\s*:')),
]

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
SIMPLE_TOKEN_RE = re.compile(r"[a-z0-9_]+")
HYPHEN_TOKEN_RE = re.compile(r"[a-z0-9_]+(?:-[a-z0-9_]+)+")


def normalize_ascii(text: str) -> str:
    return (
        unicodedata.normalize("NFKD", text)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )


def sha256_norm(token: str) -> str:
    return hashlib.sha256(normalize_ascii(token).encode("utf-8")).hexdigest()


def load_forbidden_hashes(repo_root: pathlib.Path) -> set[str]:
    hashes = set(FORBIDDEN_TOKEN_SHA256)
    local_list = repo_root / ".privacy-denylist.local"
    if local_list.is_file():
        for line in local_list.read_text(encoding="utf-8", errors="replace").splitlines():
            item = line.strip()
            if item and not item.startswith("#"):
                hashes.add(sha256_norm(item))
    return hashes


def check_path(rel_path: str) -> list[str]:
    issues: list[str] = []
    norm_p = rel_path.replace("\\", "/")
    lower_p = norm_p.lower()
    name = pathlib.PurePosixPath(lower_p).name
    for pref in FORBIDDEN_PATH_PREFIXES:
        if lower_p.startswith(pref):
            issues.append(f"FORBIDDEN_PATH_PREFIX ({pref}): {rel_path}")
    if name in FORBIDDEN_FILENAMES or name.startswith(".env."):
        issues.append(f"FORBIDDEN_FILENAME: {rel_path}")
    for ext in FORBIDDEN_EXTENSIONS:
        if lower_p.endswith(ext):
            issues.append(f"FORBIDDEN_EXTENSION ({ext}): {rel_path}")
    if lower_p.endswith(".jsonl") and not lower_p.startswith("data/public_samples/"):
        issues.append(f"FORBIDDEN_JSONL_LOCATION: {rel_path}")
    return issues


def scan_text(label: str, text: str, forbidden_hashes: set[str], is_self: bool = False) -> list[str]:
    issues: list[str] = []
    norm = normalize_ascii(text)
    candidates: set[str] = set(SIMPLE_TOKEN_RE.findall(norm))
    candidates.update(HYPHEN_TOKEN_RE.findall(norm))
    for tok in candidates:
        h = hashlib.sha256(tok.encode("utf-8")).hexdigest()
        if h in forbidden_hashes:
            issues.append(f"FORBIDDEN_TOKEN_HASH ({h[:12]}...) in {label}")
    if not is_self:
        for pat_name, regex in STRUCTURAL_PATTERNS:
            if regex.search(text):
                issues.append(f"STRUCTURAL_PATTERN ({pat_name}) in {label}")
        for m in EMAIL_RE.finditer(text):
            domain = m.group(1).lower()
            if domain not in ALLOWED_EMAIL_DOMAINS:
                issues.append(f"NON_NOREPLY_EMAIL ({domain}) in {label}")
    return issues


def run_git(repo_root: pathlib.Path, args: list[str]) -> bytes:
    proc = subprocess.run(
        ["git", "-C", str(repo_root), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return proc.stdout


def decode_safe(data: bytes) -> str | None:
    if b"\x00" in data[:4096]:
        return None
    return data.decode("utf-8", errors="replace")


def validate_csv_bytes(label: str, text: str) -> list[str]:
    issues: list[str] = []
    rows = list(csv.reader(text.splitlines()))
    if len(rows) < 2:
        issues.append(f"CSV_TOO_FEW_ROWS: {label}")
        return issues
    ncols = len(rows[0])
    for idx, row in enumerate(rows[1:], start=2):
        if len(row) != ncols:
            issues.append(f"CSV_COL_MISMATCH ({label} line {idx}: expected {ncols}, got {len(row)})")
    return issues


def audit_staged(repo_root: pathlib.Path, forbidden_hashes: set[str]) -> list[str]:
    issues: list[str] = []
    out = run_git(repo_root, ["diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"])
    paths = [p.decode("utf-8") for p in out.split(b"\x00") if p]
    for rel in paths:
        issues.extend(check_path(rel))
        blob = run_git(repo_root, ["show", f":{rel}"])
        text = decode_safe(blob)
        if text is None:
            continue
        is_self = (rel == "scripts/aseptic_audit.py")
        issues.extend(scan_text(f"staged:{rel}", text, forbidden_hashes, is_self=is_self))
        if rel.startswith("registry/") and rel.endswith(".csv"):
            issues.extend(validate_csv_bytes(f"staged:{rel}", text))
    return issues


def audit_working_tree(repo_root: pathlib.Path, forbidden_hashes: set[str]) -> list[str]:
    issues: list[str] = []
    tracked = [p.decode("utf-8") for p in run_git(repo_root, ["ls-files", "-z"]).split(b"\x00") if p]
    untracked = [p.decode("utf-8") for p in run_git(repo_root, ["ls-files", "--others", "--exclude-standard", "-z"]).split(b"\x00") if p]
    for rel in sorted(set(tracked) | set(untracked)):
        issues.extend(check_path(rel))
        full = repo_root / rel
        if not full.is_file():
            continue
        text = decode_safe(full.read_bytes())
        if text is None:
            continue
        is_self = (rel == "scripts/aseptic_audit.py")
        issues.extend(scan_text(f"worktree:{rel}", text, forbidden_hashes, is_self=is_self))
        if rel.startswith("registry/") and rel.endswith(".csv"):
            issues.extend(validate_csv_bytes(f"worktree:{rel}", text))
    return issues


def audit_all_history(repo_root: pathlib.Path, forbidden_hashes: set[str]) -> list[str]:
    issues: list[str] = []
    # Auditar metadatos y mensajes de todos los commits publicables (ramas, tags, remotos, HEAD)
    ref_scope = ["--branches", "--tags", "--remotes", "HEAD"]
    log_out = run_git(repo_root, ["log", *ref_scope, "--format=%H%x1f%an%x1f%ae%x1f%cn%x1f%ce%x1f%B%x1e"]).decode("utf-8", errors="replace")
    for record in log_out.split("\x1e"):
        rec = record.strip()
        if not rec:
            continue
        parts = rec.split("\x1f")
        if len(parts) < 6:
            continue
        sha, an, ae, cn, ce, body = parts[0], parts[1], parts[2], parts[3], parts[4], parts[5]
        meta = f"{an} {ae} {cn} {ce} {body}"
        issues.extend(scan_text(f"commit:{sha[:10]}", meta, forbidden_hashes, is_self=False))

    # Auditar todos los arboles historicos y sus blobs
    rev_out = run_git(repo_root, ["rev-list", *ref_scope]).decode("utf-8").splitlines()
    seen_blobs: set[tuple[str, str]] = set()
    for sha in rev_out:
        tree_out = run_git(repo_root, ["ls-tree", "-r", "-z", sha])
        for entry in tree_out.split(b"\x00"):
            if not entry:
                continue
            meta_b, path_b = entry.split(b"\t", 1)
            blob_sha = meta_b.decode("utf-8").split()[2]
            rel = path_b.decode("utf-8")
            key = (blob_sha, rel)
            if key in seen_blobs:
                continue
            seen_blobs.add(key)
            issues.extend(check_path(rel))
            blob = run_git(repo_root, ["cat-file", "-p", blob_sha])
            text = decode_safe(blob)
            if text is None:
                continue
            is_self = (rel == "scripts/aseptic_audit.py")
            issues.extend(scan_text(f"history:{sha[:8]}:{rel}", text, forbidden_hashes, is_self=is_self))
            if sha == rev_out[0] and rel.startswith("registry/") and rel.endswith(".csv"):
                issues.extend(validate_csv_bytes(f"history:{sha[:8]}:{rel}", text))
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="Auditoria aseptica y CSV del laboratorio")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--staged", action="store_true", help="Auditar cambios staged (pre-commit)")
    group.add_argument("--working-tree", action="store_true", help="Auditar archivos actuales no ignorados")
    group.add_argument("--all-history", action="store_true", help="Auditar toda la historia Git y metadatos")
    args = parser.parse_args()

    repo_root = pathlib.Path(__file__).resolve().parent.parent
    forbidden_hashes = load_forbidden_hashes(repo_root)

    if args.staged:
        issues = audit_staged(repo_root, forbidden_hashes)
        mode = "staged"
    elif args.working_tree:
        issues = audit_working_tree(repo_root, forbidden_hashes)
        mode = "working-tree"
    else:
        issues = audit_all_history(repo_root, forbidden_hashes)
        mode = "all-history"

    if issues:
        print(f"[ASEPTIC_AUDIT] FAILED ({mode}): {len(issues)} issue(s) found:", file=sys.stderr)
        for item in sorted(set(issues)):
            print(f"  - {item}", file=sys.stderr)
        return 1

    print(f"[ASEPTIC_AUDIT] PASS ({mode}): 0 violations, {len(forbidden_hashes)} protected SHA-256 tokens checked.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
