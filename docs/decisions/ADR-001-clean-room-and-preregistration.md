# ADR-001 — Aislamiento Clean-Room, Evaluación por UAI, Pre-registro y Blindaje Público

- **Fecha:** `2027-01-01`
- **Estado:** `PROPOSED_AWAITING_APPROVAL` (reglas de higiene y privacidad ya activas)

## Contexto
Se requiere investigar con rigor científico si un paso intermedio que limpie y ordene prompts largos dictados por voz mejora o empeora el desempeño de un agente/LLM frente a enviar la transcripción en bruto. Existen riesgos de sesgo de confirmación, juicios subjetivos ("parece mejor"), sobre-borrado de instrucciones, pérdida de contexto entre sesiones y exposición accidental de datos privados al publicar el repositorio.

## Decisiones
1. **Aislamiento Clean-Room estricto:** no leer ni reutilizar experimentos, prototipos o skills locales previos externos a este repositorio; basar Fase 0 exclusivamente en investigación verificada en vivo (`arXiv`, `Hugging Face`) y datasets públicos más un corpus privado montado localmente fuera de Git.
2. **Evaluación atómica objetiva (`UAI` + `DRFR` + `MiniCheck`):** sustituir notas subjetivas globales (1–5) por descomposición binaria auditable en **Unidades Atómicas de Intención (`UAI`)**, verificación programática (`IFEval`/tests) y verificación de *entailment* (`bespokelabs/Bespoke-MiniCheck-7B`), más comparación pareada a doble ciego **AB/BA** calibrada con acuerdo humano $\kappa \ge 0.80$.
3. **Arquitectura candidata principal de máximo determinismo (`A3_CLAUSE_JSON_DETERMINISTIC`):** ante la evidencia de *over-deletion* en LLMs generativos (`arXiv:2509.20321`) y el colapso de clasificadores de tokens en autorrectificaciones (`RV F1 = 0.315`), separar:
   - Segmentación determinista en cláusulas `[S1..Sn]`.
   - Clasificación/extracción estructurada con decodificación restringida (`CFG`/`JSON Schema`, `temp=0.0`).
   - Guardrails programáticos (cobertura completa, conservación literal de identificadores/negaciones/permisos `LIEC`, preservación deíctica) y ensamblado determinista en Python con fallback seguro a `A0_RAW`.
4. **Pre-registro y sistema anti-amnesia:** congelar hipótesis (`H1.1`..`H2.5`) y umbrales Go/No-Go en `registry/hypotheses.csv` antes de escribir código, mantener trazabilidad obligatoria en `registry/*.csv` + `MEMORY.md` + GitHub, y registrar explícitamente tanto éxitos como resultados negativos o nulos.
5. **Infraestructura sin quemar cuota:** usar `Cloud_GPU_40GB` (clase NVIDIA A100-40GB; URL privada almacenada únicamente en `.local/CONTEXT_PRIVATE.md`) como nodo primario (`bf16` para 1.7B–14B y `Bespoke-MiniCheck-7B`; `FP8`/`QAT-4bit` para 26B–35B). La estación GPU dedicada externa de 32 GB permanece reservada para otras cargas de producción. No imponer límites de latencia hasta superar Puerta 2.
6. **Blindaje aséptico para publicación abierta (`SECURITY_AND_PRIVACY.md`):** aplicar 4 capas (`.gitignore`, auditoría SHA-256 Zero-Knowledge + regex + validación CSV en `scripts/aseptic_audit.py`, hooks `pre-commit`/`pre-push` y GitHub Actions CI) para garantizar que nunca se filtren transcripciones privadas ni referencias a otros proyectos.

## Consecuencias
- **Positivas:** comparaciones reproducibles sin ruido de cuantización en Puerta 1, protección frente a *over-deletion* y escalamiento de permisos, inmunidad ante pérdida de memoria entre sesiones y repositorio publicable como investigación abierta.
- **Compromisos:** mayor rigor inicial (anotación de `UAI` gold, calibración humana de `n=30` pares y disciplina de auditoría previa a cada push).
