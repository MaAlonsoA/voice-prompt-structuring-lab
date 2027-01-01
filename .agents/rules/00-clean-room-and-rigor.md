# Regla 00 — Clean-Room, Rigor Científico y Checklist Pre-Commit

Aplica a todo agente y colaborador en cada cambio de código, datos o documentación.

## Checklist obligatorio antes de cada `git commit`

### 1. Aislamiento Clean-Room y privacidad pública
- [ ] No se ha leído, importado, citado ni reutilizado ningún archivo de experimentos, prototipos o skills locales previos externos a este repositorio.
- [ ] Ninguna transcripción real, audio (`.wav`, `.mp3`, `.m4a`, `.ogg`, `.flac`, `.opus`), `.jsonl` privado, ruta local absoluta, URL privada de notebook/nube, correo personal, token ni nombre de proyecto externo aparece en `git diff --cached`.
- [ ] `data/private/`, `.local/` y `.privacy-denylist.local` permanecen ignorados por `.gitignore`.
- [ ] Toda referencia nueva a papers, benchmarks, datasets o modelos proviene de consulta en vivo y lleva fecha verificada.

### 2. Integridad de pre-registro (Anti p-hacking)
- [ ] Ningún umbral Go/No-Go en `registry/hypotheses.csv` ni en `docs/fase-0-protocolo-laboratorio.md` ha sido relajado tras ver resultados.
- [ ] Si se propone una nueva hipótesis o ajuste metodológico, existe un `ADR-XXX` nuevo y se etiqueta claramente como análisis exploratorio o nueva versión pre-registrada.
- [ ] Todos los resultados nulos, negativos o abortados están registrados con el mismo detalle que los positivos (solo métricas agregadas e IDs opacos).

### 3. Integridad del doble ciego y controles
- [ ] El evaluador `blind-judge` jamás recibe el nombre del modelo, arquitectura, brazo experimental ni rutas que filtren la procedencia.
- [ ] En comparaciones pareadas, cada par se evalúa en doble orden **AB y BA** aleatorizado.
- [ ] En Puerta 1 existe control negativo de prompts limpios (`CODR`) y verificación exacta de literales (`LIEC`).
- [ ] En Puerta 2 existe control causal de **Turno Sonda Idéntico** para contexto acumulado y control negativo de desorden (`A4_SHUFFLE_NEG_CONTROL`).

### 4. Trazabilidad persistente y auditoría automática
- [ ] `MEMORY.md` refleja el estado actual real, bloqueos y siguiente acción exacta.
- [ ] `registry/experiments_log.csv` contiene fila nueva para cada corrida ejecutada (con `n_items`, `delta`, `ci95`, `p_value_holm`, `decision` y `git_commit`).
- [ ] `registry/failures_and_findings.csv` documenta cualquier fallo técnico, limitación de idioma, alucinación o hallazgo inesperado.
- [ ] `python3 scripts/aseptic_audit.py --working-tree` finaliza con **0 violaciones** (también valida que `registry/*.csv` tenga columnas homogéneas).
