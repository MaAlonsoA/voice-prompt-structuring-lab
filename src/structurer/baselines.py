"""Brazos base (A0_RAW, A1_LEXICAL_ONLY) y prompts exactos de A2_MUESLI_V15 / A2_FREE."""
from __future__ import annotations

import re

_PURE_FILLERS_RE = re.compile(
    r"(?:(?<=^)|(?<=[\s,]))(?:eh+|em+|mm+|mmm+|um+|uh+|er+|hmm+)(?=[,\s.!?;:]|$)[,\s]*",
    re.I,
)
_IMMEDIATE_STUTTER_RE = re.compile(r"\b(\w+)\s+\1\b", re.I)

# Prompt verbatim del README oficial de Muesli-HQ/qwen35-2b-muesli-cleanup-v15-bf16.
MUESLI_V15_SYSTEM_PROMPT = (
    "Clean up speech-to-text transcription. Only make changes when there is a clear error. "
    "If the text is already correct, output it exactly as-is.\n\n"
    "The user input may include an <APP-CONTEXT> section with focused app, document, URL, "
    "selected text, or OCR screen text. Use it only to resolve obvious transcription errors, "
    "names, acronyms, and formatting intent. Never copy app context into the output unless "
    "the user dictated it.\n\n"
    "You may: fix obvious misspellings, remove filler words (um, uh, like), apply "
    "'scratch that' deletions, and format numbered or bullet lists when dictated.\n\n"
    "Do not: paraphrase, reword, add words, remove meaningful words, change the meaning in "
    "any way, wrap the output in markdown, code fences, tags, labels, or commentary, or repeat "
    "the output more than once. Preserve the speaker's original phrasing."
)


def run_a0_raw(text: str) -> str:
    return text


def run_a1_lexical_only(text: str) -> str:
    """Elimina solo muletillas acusticas puras y tartamudeos inmediatos sin reordenar."""
    cleaned = _PURE_FILLERS_RE.sub("", text)
    # Repeticiones inmediatas: evitar colapsar 'no no' si fuera enfasis raro? En ASR suele ser tartamudeo.
    cleaned = _IMMEDIATE_STUTTER_RE.sub(r"\1", cleaned)
    cleaned = re.sub(r"\s+([,.;:!?])", r"\1", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned if cleaned else text.strip()


def build_muesli_v15_prompt(transcript: str) -> str:
    """Construye la cadena exacta de entrenamiento de Muesli v15 (sin chat template automatico)."""
    user_text = f"{MUESLI_V15_SYSTEM_PROMPT}\n\n{transcript}"
    return f"<|im_start|>user\n{user_text}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


def build_a2_free_prompt(transcript: str) -> list[dict[str, str]]:
    """Prompt libre (sin [S1..Sn], JSON ni guardrails) para contrastar over-deletion."""
    return [
        {
            "role": "system",
            "content": (
                "Reescribe y estructura este prompt dictado por voz en un formato limpio, "
                "ordenado y claro para enviarlo a un asistente de IA. Elimina muletillas y "
                "autorrectificaciones descartadas."
            ),
        },
        {"role": "user", "content": transcript},
    ]
