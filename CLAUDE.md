# CLAUDE.md

Lee íntegramente @AGENTS.md, @MEMORY.md y @SECURITY_AND_PRIVACY.md antes de actuar.

## 5 reglas inquebrantables
1. **Clean-Room y Repositorio Público Aséptico:** prohibido leer prototipos locales previos externos al repo y prohibido commitear transcripciones, audios, rutas absolutas, URLs privadas de nube, correos personales o nombres de proyectos privados. Los punteros privados viven solo en `.local/CONTEXT_PRIVATE.md` (ignorado por Git).
2. **Pre-registro y puertas:** no escribas código experimental ni ejecutes pruebas antes de la aprobación explícita sobre `docs/fase-0-protocolo-laboratorio.md`. No modifiques umbrales Go/No-Go *post-hoc*.
3. **Anti-amnesia (CSV + MEMORY + Git):** al cerrar cada paso o experimento (también fallos y resultados nulos), actualiza `MEMORY.md`, `registry/experiments_log.csv` y/o `registry/failures_and_findings.csv` usando solo métricas agregadas e IDs opacos, y pasa `python3 scripts/aseptic_audit.py --working-tree` antes de commitear.
4. **Cómputo sin quemar cuota:** usa como nodo primario `Cloud_GPU_40GB` (sesión documentada solo en `.local/CONTEXT_PRIVATE.md`) para `bf16` (1.7B–14B), `Bespoke-MiniCheck-7B` (`bf16`) y 26B–35B (`FP8`/`QAT-4bit`). La estación GPU externa de 32 GB queda libre para otras cargas. No impongas límites de latencia antes de superar Puerta 2.
5. **Juez ciego aislado:** cualquier evaluación de calidad usa `.agents/agents/blind-judge.md` en formato AB/BA aleatorizado, sin acceso al nombre del modelo ni al código del estructurador.
