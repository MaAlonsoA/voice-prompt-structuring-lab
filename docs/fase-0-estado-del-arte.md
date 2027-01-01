# Fase 0 — Estado del Arte Verificado en Vivo

> **Fecha de verificación en vivo:** `2027-01-01` (consultas directas a arXiv API, Hugging Face Hub API y web).
> **Regla:** Ninguna cifra, ID de modelo ni paper aquí listado depende de memoria estática sin verificación.

### Ampliación del 1 de enero de 2027 · Alcance de las ediciones y dependencia entre turnos

- La [ficha de Kirinki v2](https://huggingface.co/FeanorLabs/Kirinki-110M/tree/8ac5740cafdc1a3b3dbb1d7af26cead32ed9e716) ofrece un editor de 14 millones de parámetros con 16 etiquetas de edición por palabra además del reconocedor de voz. El etiquetado limita las sustituciones libres. Borrar una negación o conservar una cifra corregida puede cambiar el encargo sin introducir una palabra nueva. La ficha declara inglés. Es una arquitectura de interés para controles y carecemos de una medición propia de fidelidad en español.
- [AudioAgentBench v1](https://arxiv.org/abs/2612.04598v1) y su [proyecto público](https://github.com/Design-Arena/audio-agent-bench) permiten seguir una rectificación a lo largo de una tarea con estado y acciones previstas. Seis guiones sostienen centenares de turnos. Las variantes de voz o repeticiones de una misma tarea permiten examinar sensibilidad de ejecución. Para medir contexto conviene informar el primer error y sus consecuencias posteriores por separado. El inventario de las [seis trazas](../scripts/count_audio_traces.py) usa los archivos de texto fijados por revisión, sin reproducir audio ni ejecutar acciones.

### Vincular cada dato con su objeto · Consulta del 1 de enero de 2027

Alguien que dicta una lista puede corregir el número de plazas de un turno y mantenerlo en otro. Recuperar las dos cifras deja todavía dos preguntas abiertas. ¿A qué turno corresponde cada cifra? ¿Cuál es la cantidad vigente después de la rectificación?

| Investigación consultada | Qué examinó | Aplicación al laboratorio |
|---|---|---|
| [Mixing Mechanisms, ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/2eeff35664016c7f0f8aa704f0d9a83e-Abstract-Conference.html) | Nueve modelos en diez tareas de asociación. La posición resulta menos fiable al aumentar el número de entidades. | Variar por separado orden de mención, objeto consultado e identidad del que se puede modificar. |
| [Seguimiento de entidades, EMNLP 2026](https://aclanthology.org/2026.emnlp-main.1238/) | Estudia cómo cambia la asociación entre una entidad y su atributo cuando cambia el estado, con intervenciones en modelos Gemma y Llama. | Registrar tanto la relación que se retira como la relación final y comprobar si la anterior sigue vigente para otro objeto. |
| [Liu y colaboradores, prepublicación v1 del 28 de diciembre de 2026](https://arxiv.org/abs/2612.44462v1) | Aísla errores en los que se recupera información presente en el documento y se atribuye a otra entidad. | Distinguir un intercambio de objetos de una invención o una omisión, incluso cuando coinciden todas las palabras relevantes. |

Cada estudio examina tareas y modelos propios. Comparar dos órdenes de salida en [ADR-014](decisions/ADR-014-diagnostico-orden-lector.md) puede revelar un intercambio observable. Para explicar el mecanismo interno de un modelo haría falta una intervención distinta.

---

## 1. Síntesis ejecutiva: la brecha científica

La literatura reciente (2024–2026) ha investigado por separado tres piezas del problema:
1. **Limpieza de disfluencias en habla/ASR** (*DRES*, *VocalBench-DF*, *WildSpeech-Bench*).
2. **Reescritura y optimización automática de prompts** (*BPO*, *RaR*, *Inverse Scaling*).
3. **Descontextualización conversacional y degradación multi-turno** (*CQR*, *Lost in Multi-Turn*, *MultiChallenge*).

**Qué NO está resuelto (brecha que justifica este laboratorio):** casi ningún estudio evalúa de extremo a extremo **dictados largos, multi-idea, desordenados y autorrectificados en español/spanglish** dirigidos a agentes de trabajo/programación, midiendo simultáneamente: (a) no-omisión estricta de restricciones y permisos, (b) el daño del *contexto ciego* en turnos $t > 1$, (c) el ahorro neto de tokens incluyendo *reasoning tokens*, y (d) la contaminación del historial acumulado en turnos posteriores.

---

## 2. Evidencia científica por ejes

### Eje 1 — Disfluencias, autorreparaciones y el peligro del sobre-borrado (*over-deletion*)
| Estudio / Recurso | Evidencia clave | Implicación directa para nuestro laboratorio |
|---|---|---|
| **Teleki et al. (`arXiv:2509.20321`)** — *"Conversational Speech Reveals Structural Robustness Failures in SpeechLLM Backbones"* | Introduce **DRES** (*Disfluency Removal Evaluation System*). Demuestra que modelos generativos y de razonamiento **sobre-borran sistemáticamente contenido fluido válido (*over-deletion*)** por sesgo hacia la abstracción semántica, y pierden estabilidad en transcripciones largas salvo que se segmenten previamente. | Justifica segmentar en cláusulas `[S1..Sn]`, añadir guardrail de cobertura total y medir **`CODR`** (*Clean Over-Deletion Rate*) como control negativo obligatorio. |
| **Liu et al. (`arXiv:2510.15406`, Oct 2025)** — *VocalBench-DF* (HF: `VocalNet/VocalBench`) | Evalúa 22 Speech-LLMs separando *disfluencias locales* (muletillas, repeticiones cortas) de *disfluencias globales* (falsos comienzos, autorrectificaciones, divagación estructural). La mayor degradación ocurre en las reparaciones estructurales globales. | No basta probar muletillas ("eh", "este"); el banco debe incluir rectificaciones globales y rodeos largos. |
| **Tencent *WildSpeech-Bench* (Sept 2025)**, ***VoiceBench* (Chen et al., `arXiv:2410.17196`, TACL)** y ***Uh-Mazing* (2024–2025)** | Documentan la brecha voz→texto en seguimiento de instrucciones (*modality gap*). Estudios HCI sobre prompts por voz vs escritos muestran menor éxito al primer intento en voz en bruto, pero la brecha **desaparece cuando el usuario edita la transcripción antes de enviarla**. | Confirma que la limpieza *humana* ayuda, pero deja abierta la pregunta de si un *LLM intermedio* alcanza esa ganancia sin introducir omisiones ni alucinaciones. |
| **Clasificadores ligeros de tokens en HF:** `arielcerdap/modernbert-disfluency-expA-realonly` | En test real (FluencyBank): **`FP` F1 = 0.994**, **`PW` F1 = 0.888**, **`RP` F1 = 0.802**, pero **`RV` (revisiones/autorrectificaciones) se desploma a F1 = 0.315**. | Descarta resolver dictados complejos solo con *token-tagging* ligero (`FND-002`); hace falta razonamiento semántico sobre cláusulas. |
| **`addyo07/dictation-disfluency-english` (act. `2026-12-26`)** | Benchmark reciente de dictado de escritorio que consagra el **`0.00%` clean over-deletion** como métrica crítica junto al exact match en habla disfluente. | Incorporamos `clean over-deletion` (`CODR`) en Puerta 1 con umbral $\le 1.0\%$. |

### Eje 2 — Orden de las ideas, formato, *Inverse Scaling* y *Overthinking*
| Estudio | Evidencia clave | Implicación directa |
|---|---|---|
| **Chen et al. (`arXiv:2402.08939`, Google DeepMind & Stanford, ICML 2024)** — *"Premise Order Matters in Reasoning with Large Language Models"* | Reordenar las premisas de un problema sin eliminar ni una sola palabra provoca caídas de **>30% en precisión** (`R-GSM`). | Fundamenta teóricamente que *reordenar* cláusulas caóticas puede mejorar el rendimiento incluso con igual información. Respalda el control `A4_SHUFFLE_NEG_CONTROL`. |
| **He et al. (`arXiv:2411.10541`)** — *"Does Prompt Formatting Have Any Impact on LLM Performance?"* | Alternar entre texto plano, Markdown, JSON y YAML causa variaciones de hasta **40%** en modelos pequeños/medios y sensibilidad no nula en frontera; no hay un formato único universalmente óptimo. | El formato de ensamblado determinista (Markdown con secciones explícitas vs prosa ordenada) debe tratarse como variable controlada. |
| **Cheng et al. (`arXiv:2311.04155`, *BPO*)** y **Deng et al. (`arXiv:2311.04205`, *RaR*)** vs **Zhou et al. (`arXiv:2505.08303`, May 2025)** | *BPO* y *RaR* mejoran modelos pequeños/medios; sin embargo, Zhou et al. evidencian **escalado inverso (*Inverse Scaling*)**: al crecer la escala y alineación de los LLMs frontera, la ganancia marginal de reescribir prompts con BPO cae drásticamente. | Obliga en **Puerta 2** a probar modelos locales **y** frontera por separado; nunca asumir transferencia automática. |
| **Aggarwal et al. (`arXiv:2508.13141`, *OptimalThinkingBench*)**, **Kumar et al. (*OverThink*)**, **Zhou et al. (`arXiv:2611.21946`, Nov 2026)** y **Wang & Hou (`arXiv:2612.49677`, 31 Dic 2026)** | Prompts ambiguos, ruidosos o con señales contradictorias (típicos de dictados con rectificaciones mal puntuadas) disparan bucles metacognitivos (*"wait..."*) que inflan tokens de razonamiento y causan *harmful overthinking* (deriva de veredictos correctos). | Sustenta la hipótesis `H2.2` de medir explícitamente **`agent_reasoning_tokens`** (no solo tokens de entrada). |

### Eje 3 — Contexto multi-turno y el problema del contexto ciego (*CQR*)
| Estudio / Benchmark | Evidencia clave | Implicación directa |
|---|---|---|
| **Laban et al. (`arXiv:2505.06120`, Microsoft & Salesforce, May 2025)** — *"LLMs Get Lost In Multi-Turn Conversation"* | En 6 tareas (código, matemáticas, SQL, function calling...), instrucciones fragmentadas/ruidosas en multi-turno causan una **caída media del 39%** y **+112% de inestabilidad**. Una mala asunción temprana (*"Wrong Turn"*) contamina el historial y el modelo casi nunca se recupera. | Motiva directamente la hipótesis `H2.4` de limpieza del contexto acumulado mediante el **experimento causal del Turno Sonda Idéntico ($T=7$)**. |
| **Scale AI *MultiChallenge* (`arXiv:2501.17399`, Ene 2025; HF: `ScaleAI/MultiChallenge`)** | Incluso modelos frontera caen **por debajo del 50%** combinando retención de instrucciones del turno 1, edición versionada, memoria inferencial y autocoherencia. | Da la taxonomía ideal para diseñar las sesiones sonda multi-turno de Puerta 2. |
| **Conversational Query Rewriting (CQR): `CANARD`, `QReCC`, `TopiOCQA`, `TREC iKAT`, *DVCQR*, *AdaRewriter* (2025–2026)** | Cuando un turno contiene elipsis o anáfora (*"aplica lo mismo al otro archivo pero sin el flag de antes"*), un reescritor ciego al historial corrompe referentes si intenta expandir o parafrasear libremente. | Define el experimento de 3 brazos en **Puerta 1.2**: comparar dictado bruto vs `Blind-Struct` (con invariante estricto de preservación deíctica) vs `LightCtx-Struct` (resumen de entidades + turno $t-1$). |

### Eje 4 — Evaluación atómica objetiva y arquitecturas deterministas
- **Qin et al. (`arXiv:2401.03601`, *InFoBench*):** propone **DRFR** (*Decomposed Requirements Following Ratio*), descomponiendo encargos en requisitos binarios atómicos (Sí/No) para eliminar juicios subjetivos holísticos.
- **Verificación determinista (`google/IFEval`, `danish-foundation-models/multi-ifeval` act. `2026-07-19`):** restricciones verificables 100% por código (y con variantes multilingües).
- **Tang, Laban & Durrett (`arXiv:2404.10774`, *MiniCheck* / `bespokelabs/Bespoke-MiniCheck-7B`):** verifica *entailment* de afirmaciones atómicas contra el texto fuente con precisión nivel GPT-4 a ~1/400 del coste; ideal para ejecutarse en `bf16` en un nodo GPU de 40 GB VRAM.
- **Constrained Decoding (`XGrammar`, `Outlines`, `vLLM guided_json`, `llama.cpp` GBNF):** máscaras de logits mediante CFG/FSM garantizan 100% de validez sintáctica del JSON de extracción, evitando fallos de parseo y reintentos aleatorios.

---

## 3. Catálogo verificado en vivo de Datasets Públicos (a 1 de enero de 2027)

| Dataset ID | Fuente / Acceso | Idioma | Fenómenos cubiertos | Uso en el laboratorio | Actualizado |
|---|---|---|---|---|---|
| `addyo07/dictation-disfluency-english` | HF (CC-BY-SA-4.0) | EN | Dictado de escritorio real/auditado, muletillas, autorrectificaciones, prompts limpios (`clean over-deletion`) | Puerta 1 (`H1.1`, `H1.4`) | `2026-12-26` |
| `google-research-datasets/disfl_qa` | HF (público) | EN | Preguntas con autorrectificaciones contextuales (dato descartado compite con el final) | Puerta 1 (`RIL`) y Puerta 2 | `2024-08-08` |
| `basis-ai/basis-conversations-1500` | HF (requiere token/permiso HF) | ES (`es-ES` y variantes) | Habla espontánea etiquetada con *self-repair*, *fillers*, *repeats*, *restarts*, cláusulas abandonadas | Puerta 1 (español real) | `2026-09-23` |
| `Luel-ai/luel-conversational-speech-samples` | HF | ES / EN | Sesiones espontáneas con índices de disfluencia y espontaneidad | Complemento ES/EN Puerta 1 | verificado `2027-01-01` |
| `amaai-lab/DisfluencySpeech` | HF (público) | EN | Transcripciones multi-nivel bruto anotado vs texto limpio estilo escrito | Puerta 1 (referencia) | `2024-06-27` |
| `Hebrish/Disfluent-Read-Sentences` | HF (público) | EN | Sentencias disfluentes paralelas | Smoke tests / estrés sintético | `2026-11-25` |
| `VocalNet/VocalBench` (`VocalBench-DF`) | HF (público) | EN | Disfluencias locales vs globales (restarts, correcciones, divagación) | Taxonomía Puerta 1 / Puerta 2 | `2026-01-16` |
| `tencent/WildSpeech-Bench` | HF (público) | EN | Habla espontánea "in the wild" e interrupciones | Contexto/referencia | `2025-09-29` |
| `google/IFEval` & `danish-foundation-models/multi-ifeval` | HF (público) | EN / Multi (incl. ES) | Instrucciones con restricciones verificables 100% por código | Puerta 2 (`Programmatic Pass Rate`) | `2026-07-19` |
| `ScaleAI/MultiChallenge` | HF (público) | EN | Retención de instrucciones T1, edición versionada, memoria inferencial, autocoherencia | Puerta 2 (multi-turno / Turno Sonda $T=7$) | `2026-03-31` |
| `DeepPavlov/canard` / `uva-irlab/canard_quretec` | HF (público) | EN | Historial + turno con anáfora/elipsis + query descontextualizada | Puerta 1.2 (Contexto Ciego) | `2026-03-11` |
| **`PRIVATE-SPOKEN-CORPUS`** | Local privado (`data/private/`, excluido de Git) | ES / Spanglish | Dictados reales de trabajo/agentes | Puerta 1 y Puerta 2 (`PENDING_LOCAL_MOUNT`) | pendiente |

---

## 4. Catálogo verificado en vivo de Modelos en Hugging Face (a 1 de enero de 2027)

### 4.1 Presupuesto de VRAM en nuestro nodo primario (`Cloud_GPU_40GB`)
Disponer de **40 GB VRAM** en la nube permite:
- **Ejecutar en `bf16` puro** (sin ruido de cuantización) todos los candidatos de 1.7B a 14B (~4 GB a ~29 GB VRAM).
- **Ejecutar `bespokelabs/Bespoke-MiniCheck-7B` en `bf16`** (~15 GB VRAM) como verificador automático de *entailment*.
- **Ejecutar los MoEs y densos grandes de finales de 2026 (`26B–35B`) en `FP8` / `QAT-4bit`** con `vLLM` + `XGrammar`/`Outlines` dejando amplio espacio para KV-cache.

### 4.2 Modelos especializados (limpieza de dictado, disfluencias, reescritura y verificación)
| Model ID | Licencia | Base / Params | VRAM est. | Nota crítica verificada en HF |
|---|---|---|---|---|
| `Muesli-HQ/qwen35-2b-muesli-cleanup-v15-bf16` | Apache 2.0 | `Qwen3.5-2B` (2B) | ~4.5 GB (`bf16`) | Actualizado `2026-12-20`. Vocabulario completo. [Corrección del 2027-01-01](decisions/ADR-009-muesli-es-en.md) tras revisar la ficha. Solo declara inglés. El español se investiga como transferencia. |
| `Muesli-HQ/qwen35-2b-muesli-cleanup-v16-mlx-8bit` | Apache 2.0 | Merge `0.6*v14 + 0.4*v15` (2B) | ~2 GB (MLX 8-bit) | Actualizado `2026-12-29`. **Hallazgo `FND-003`:** poda de vocabulario a inglés (`248,320 -> 65,536` tokens con byte-fallback UTF-8). Comparar frente a `v15` en ES para no confundir poda con fallo de arquitectura. |
| `Muesli-HQ/lfm3-1.7b-muesli-cleanup-v15-bf16` | Verificar tarjeta | `LFM3-1.7B` (1.7B) | ~3.5 GB (`bf16`) | Actualizado `2026-12-20`. También existe versión `mlx-8bit`. |
| `Glimpse-Dictation/Glimpse-C1-2B` | Glimpse-C1 (other) | LoRA sobre `Ternary-Bonsai-2-2B-mlx-2bit` | ~1–2 GB (MLX) | Actualizado `2026-12-10`. Fuerte en auto-correcciones y órdenes habladas (EN). |
| `addyo07/disfluency-cleanup-en` | Apache 2.0 | Token classification | <1 GB | Actualizado `2026-12-26`. Baseline `A1_LEXICAL_ONLY` extractivo con `0.00%` clean over-deletion en EN. |
| `arielcerdap/modernbert-disfluency-expA-realonly` | Verificar tarjeta | `ModernBERT-base` (~149M) | <1 GB | Fuerte en `FP/PW/RP`, débil en `RV` (`F1 = 0.315`). Útil solo como señal auxiliar o baseline `A1`. |
| `zai-org/BPO` | Verificar tarjeta | `Llama-2-7B-chat-hf` (7B) | ~14 GB (`bf16`) | Baseline histórico de *Black-Box Prompt Optimization* para contrastar embellecimiento generativo vs fidelidad. |
| `bespokelabs/Bespoke-MiniCheck-7B` | Verificar tarjeta | 7B | ~15 GB (`bf16`) | **Verificador oficial de *entailment* atómico (`HIR`) en Puerta 1**, coste API cero en `Cloud_GPU_40GB`. |

### 4.3 Modelos abiertos generales recientes (finales de 2026) candidatos a `A3` y agentes destino
| Model ID | Licencia | Total / Activos | Precisión en `Cloud_GPU_40GB` | VRAM est. | Mod. HF |
|---|---|---|---|---|---|
| `LiquidAI/LFM3-1.7B` | Verificar | 1.7B / 1.7B | `bf16` | ~4 GB | `2026-12-31` |
| `Qwen/Qwen3.5-2B` | Apache 2.0 | 2B / 2B | `bf16` | ~4.5 GB | `2026-03` |
| `Qwen/Qwen3.5-4B` | Apache 2.0 | 4B / 4B | `bf16` | ~9 GB | `2026-03-02` |
| `google/gemma-4-E2B-it` / `google/gemma-4-E4B-it` | Apache 2.0 | E2B / E4B | `bf16` (o `qat-q4_0-gguf` en local) | ~6 / ~10 GB | `2026-11-03` |
| `HuggingFaceTB/SmolLM3-3B` | Verificar | 3B / 3B | `bf16` | ~7 GB | `2026-12-15` |
| `mistralai/Ministral-3-3B-Instruct-2512` | Apache 2.0 (tier) | 3B / 3B | `bf16` | ~7 GB | `2026-11` |
| `microsoft/Phi-4-mini-instruct` | MIT | 3.8B / 3.8B | `bf16` | ~8 GB | verificado |
| `microsoft/Aion-1.0-Instruct-2.3B` | Verificar | 2.3B / 2.3B | `bf16` | ~5 GB | `2026-12-14` |
| `Qwen/Qwen3.5-9B` | Apache 2.0 | 9B / 9B | `bf16` | ~19 GB | `2026-03-02` |
| `mistralai/Ministral-3-8B-Instruct-2512` | Apache 2.0 | 8B / 8B | `bf16` | ~17 GB | `2026-11-24` |
| `mistralai/Ministral-3-14B-Instruct-2512` | Apache 2.0 (verificar) | 14B / 14B | `bf16` | ~29 GB | `2026` |
| `google/gemma-4-12B-it` | Apache 2.0 | 12B / 12B | `bf16` (o `qat-q4_0-gguf`) | ~25 GB | `2026` |
| **`google/gemma-4-26B-A4B-it`** | Apache 2.0 | **26B / 4B activos** (MoE) | `QAT-int4` / `FP8` | ~16–28 GB | `2026-07-20` |
| **`Qwen/Qwen3.6-35B-A3B`** (y `-FP8`) | Verificar | **35B / 3B activos** (MoE) | `FP8` (`vLLM`) | ~36 GB (tight) / `int4` ~20 GB | `2026-11-20` |
| **`Qwen/Qwen4-35B-A3B`** (y `-FP8`) | Verificar | **35B / 3B activos** (MoE) | `FP8` (`vLLM`) / `int4` | ~36 GB / ~20 GB | `2026-12-08` |
| `Qwen/Qwen3.6-27B` (y `-FP8`) | Verificar | 27B / 27B | `FP8` (`vLLM`) | ~29 GB | `2026-11-20` |
| `google/gemma-4-31B-it` | Apache 2.0 | 31B / 31B | `int4`/`QAT` | ~20 GB | `2026` |
| `deepseek-ai/DeepSeek-V4.1-Flash-1214` | Referencia abierta/API | Grande | API / no 40GB full | — | `2026-12-14` |

*(Los modelos exactos y su VRAM real en `Cloud_GPU_40GB` se validarán con un smoke test rápido tras aprobar el protocolo; si `Qwen4-35B-A3B-FP8` queda justo de KV-cache en 40 GB, se usará cuantización 4-bit.)*

---

## 5. Conclusiones operativas de Fase 0
1. **El mayor riesgo no es que el estructurador sea "malo redactando", sino el *over-deletion* silencioso y las autorrectificaciones mal resueltas.** Por ello Puerta 1 va primero y bloquea todo.
2. **La evidencia de *Inverse Scaling* (`arXiv:2505.08303`) impide extrapolar resultados de modelos pequeños a modelos frontera.** Puerta 2 medirá explícitamente la transferencia.
3. **Hay base teórica sólida para probar ahorro de *reasoning tokens* (`OptimalThinkingBench`, *Harmful Overthinking*) y limpieza de contexto acumulado (*Lost in Multi-Turn*, *MultiChallenge*).** El laboratorio medirá ambos causalmente, no por intuición.
