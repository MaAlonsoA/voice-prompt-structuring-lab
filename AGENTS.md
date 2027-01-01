# AGENTS.md — Instrucciones maestras del laboratorio

Este documento es la fuente canónica de reglas, arquitectura de memoria y disciplina científica para cualquier agente o colaborador que trabaje en este repositorio.

## 1. Misión del repositorio
Investigar y validar científicamente **desde cero** si pasar un dictado largo, desordenado y con autorrectificaciones por un paso intermedio que identifique, limpie y ordene las ideas aporta valor real frente a enviar el dictado en bruto al agente/LLM — o si es neutro o contraproducente.

## 2. Invariantes y prohibiciones permanentes (Clean-Room y Privacidad)
1. **Aislamiento Clean-Room absoluto:** Queda terminantemente **prohibido** leer, listar, buscar o basarse en experimentos, prototipos o skills locales previos fuera de este repositorio.
2. **Privacidad y carácter aséptico (repositorio público):** Jamás subir transcripciones reales de voz, audios, rutas locales absolutas, correos personales, URLs privadas de notebooks/unidades en la nube, credenciales ni nombres de otros proyectos privados. Todo puntero operativo privado reside exclusivamente en `.local/CONTEXT_PRIVATE.md` (ignorado por Git) y está protegido por `scripts/aseptic_audit.py` (hashes SHA-256 + regex + hooks Git + CI).
3. **Estado del arte siempre en vivo:** Prohibido afirmar qué modelos, datasets o papers son SOTA tirando de memoria del entrenamiento. Toda nueva referencia exige consulta en vivo (arXiv / Hugging Face API / web) dejando constancia de la fecha verificada.
4. **Disciplina de Puertas y Pre-registro:**
   - **Prohibido** escribir código experimental o lanzar pruebas antes de que el investigador principal apruebe el protocolo de la fase actual (`Fase 0 -> Puerta 1 -> Puerta 2 -> Fase Latencia/Despliegue`).
   - **Prohibido** pasar un candidato a Puerta 2 si no ha superado todos los criterios Go/No-Go bloqueantes de Puerta 1.
   - **Prohibido** ajustar umbrales Go/No-Go *post-hoc* (si un cambio metodológico es imprescindible, se crea un ADR en `docs/decisions/` y se registra como nueva versión).
5. **Resultados negativos como ciudadanos de primera clase:** Si enviar el dictado en bruto empata o gana, o si un modelo/arquitectura falla, debe registrarse íntegro en `registry/experiments_log.csv` y `registry/failures_and_findings.csv` usando únicamente métricas agregadas e IDs opacos.
6. **Sin techo prematuro de latencia:** En Puerta 1 y Puerta 2 no se descarta ningún enfoque por latencia; primero se demuestra si sirve y cuánto. La optimización de velocidad y despliegue se aborda únicamente si el método supera Puerta 2.

## 3. Infraestructura de cómputo y política de cuota
| Nodo | Recurso | Ubicación | Rol asignado | Política de uso |
|---|---|---|---|---|
| `Cloud_GPU_40GB` | GPU 40 GB VRAM (clase NVIDIA A100-40GB) | Sesión en la nube (URL privada en `.local/CONTEXT_PRIVATE.md`) | **Nodo primario de experimentación** (Puerta 1 y Puerta 2) | Coste de cuota API cero. Ejecuta 1.7B–14B en `bf16` puro sin cuantización, `Bespoke-MiniCheck-7B` en `bf16` (~15 GB), y modelos de 26B–35B (MoE/densos) en `FP8`/`QAT-4bit` con `vLLM` + `XGrammar`/`Outlines`. |
| `Local_Apple_Silicon_16GB` | Apple Silicon M4, 16 GB RAM unificada | Local | **Orquestación y validación determinista** | Git/GitHub, auditoría aséptica, preparación de esquemas, ensamblador Python y smoke tests MLX ligeros (0.8B–4B). |
| `External_GPU_32GB` | Estación GPU dedicada externa (32 GB VRAM) | Externa (reservada para otras cargas de producción) | **Último recurso de respaldo** | No usar salvo indisponibilidad del nodo Cloud 40 GB. Última opción para despliegue. |

## 4. Protocolo obligatorio de persistencia de contexto (Anti-Amnesia)
Ninguna decisión, hipótesis, fallo o métrica puede quedarse únicamente en la memoria efímera del chat.

### Ritual de inicio de sesión
1. Leer `MEMORY.md` completo (estado vivo, bloqueos, siguiente paso exacto).
2. Leer `docs/fase-0-protocolo-laboratorio.md` (umbrales congelados y diseño experimental).
3. Leer las últimas filas de `registry/experiments_log.csv` y `registry/failures_and_findings.csv`.
4. Comprobar `git status` y `git log -n 5 --oneline`.

### Ritual de cierre de tarea o experimento
1. Actualizar `MEMORY.md` (fecha, estado de puertas, hallazgos clave, bloqueos, siguiente acción).
2. Registrar toda corrida en `registry/experiments_log.csv` (incluidas las abortadas o nulas, con `git_commit` real e IDs opacos).
3. Registrar todo fallo, sesgo o descubrimiento relevante en `registry/failures_and_findings.csv`.
4. Si cambia una decisión de diseño, crear un nuevo ADR en `docs/decisions/ADR-XXX-*.md`.
5. Revisar el checklist de `.agents/rules/00-clean-room-and-rigor.md` y ejecutar `python3 scripts/aseptic_audit.py --working-tree`.
6. Ejecutar `git add`, `git commit` descriptivo (el hook `pre-commit` valida privacidad y CSVs) y `git push origin main` (el hook `pre-push` valida toda la historia).

## 5. Mapa del repositorio
- `AGENTS.md`: reglas maestras y protocolo operativo (este archivo).
- `CLAUDE.md`: punto de entrada compacto para asistentes CLI.
- `MEMORY.md`: estado vivo del proyecto, decisiones activas y bloqueos pendientes.
- `SECURITY_AND_PRIVACY.md`: política y arquitectura de 4 capas anti-fugas.
- `README.md`: visión general y portada pública del laboratorio.
- `docs/presentacion-fase-0.html`: presentación ejecutiva autocontenida y descargable (offline).
- `docs/fase-0-estado-del-arte.md`: investigación bibliográfica, datasets y modelos verificados en vivo.
- `docs/fase-0-protocolo-laboratorio.md`: protocolo científico pre-registrado para Puerta 1 y Puerta 2.
- `docs/decisions/`: Architecture Decision Records (`ADR-001`, ...).
- `scripts/aseptic_audit.py`: auditoría automática Zero-Knowledge (SHA-256 + regex + CSV).
- `scripts/install_hooks.sh`: instalador de hooks `pre-commit` y `pre-push`.
- `ci/aseptic-audit.yml`: plantilla de verificación continua sobre toda la historia Git (mover a `.github/workflows/` con scope `workflow`).
- `.agents/rules/00-clean-room-and-rigor.md`: checklist auditable pre-commit.
- `.agents/agents/`: definiciones de subagentes especializados.
- `registry/`: registros estructurados CSV de trazabilidad total (`hypotheses.csv`, `models_candidates.csv`, `datasets_catalog.csv`, `experiments_log.csv`, `failures_and_findings.csv`).

## 6. Catálogo de subagentes especializados (`.agents/agents/`)
- **`sota-scout`** (`.agents/agents/sota-scout.md`): búsquedas en vivo en arXiv y Hugging Face (fechas, licencias, parámetros totales/activos, poda de vocabulario multilingüe).
- **`protocol-auditor`** (`.agents/agents/protocol-auditor.md`): auditoría metodológica, potencia estadística, controles negativos, corrección Holm-Bonferroni y prevención de fugas de información.
- **`blind-judge`** (`.agents/agents/blind-judge.md`): evaluación a doble ciego AB/BA de Unidades Atómicas de Intención (`UAI`) sin ver etiquetas de sistema ni código del estructurador.
- **`lab-chronicler`** (`.agents/agents/lab-chronicler.md`): verificación de consistencia entre CSVs, `MEMORY.md`, ADRs, auditoría aséptica y commits de GitHub.
