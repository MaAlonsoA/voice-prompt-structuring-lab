# ADR-002 — Reconstrucción Semántica Tipada y Compilador Multi-Formato (`F1`–`F4`)

- **Fecha:** `2027-01-01`
- **Estado:** `PROPOSED_AWAITING_APPROVAL`

## Contexto
Durante la revisión de Fase 0 se precisó el alcance real de la intervención: **el objetivo no es únicamente limpiar disfluencias y reordenar frases en prosa**, sino **reconstruir el dictado en la representación estructural más óptima para que el LLM/chat receptor comprenda el encargo** (por ejemplo, explicitando `Idea 1`, `Hipótesis 1`, `Argumento 1`, `Objetivo`, `Subtareas`, `Restricciones`, `Prohibiciones` o `Preguntas abiertas`, según la naturaleza del dictado).

Al mismo tiempo, He et al. (`arXiv:2411.10541`) demuestran que no existe un único formato universalmente óptimo para todos los modelos (texto plano vs Markdown vs XML/JSON producen variaciones de hasta 40% en modelos pequeños/medios y sensibilidad no nula en frontera). Si además comparásemos prompts generados por LLMs distintos en cada formato, confundiríamos el efecto del *formato* con el efecto de la *redacción* o la *pérdida de información*.

## Decisión
Dividir la salida de `A3_CLAUSE_JSON_DETERMINISTIC` en **dos capas estrictamente separadas**:

1. **Capa A — Extracción Semántica Fiel a IR Tipado (JSON con `CFG`, `temp=0.0`):**
   - Clasifica el acto de habla global (`speech_act`: `TASK_EXECUTION | ANALYTICAL_IDEATION | FOLLOWUP_EDIT | MIXED`).
   - Tipa cada unidad activa con categorías ejecutivas **y** analíticas/argumentativas:
     - `GOAL`, `SUBTASK`, `HARD_CONSTRAINT`, `PROHIBITION_PERMISSION`, `CONTEXT`, `ENTITY_LITERAL`, `CONTEXT_ANCHOR`
     - `IDEA`, `HYPOTHESIS`, `ARGUMENT_EVIDENCE`, `OPEN_QUESTION`
   - Registra relaciones explícitas entre unidades (`supports`, `depends_on`, `supersedes`).
   - Pasa todos los guardrails bloqueantes de Puerta 1 (`AIR`, `CCOR`, `PER=0`, `LIEC=100%`, `HIR`, `CODR`, preservación deíctica) **una sola vez sobre el IR**.

2. **Capa B — Compilador Determinista de Formato en Python (`Format Compiler`):**
   A partir **exactamente del mismo IR JSON validado** (garantizando información idéntica, cero alucinación nueva y coste API cero), compila 4 representaciones que compiten bajo la hipótesis pre-registrada **`H2.6`** en Puerta 2:
   - **`F1_CLEAN_PROSE`:** prosa limpia y reordenada lógicamente, sin etiquetas estructurales (aísla cuánto aporta *solo ordenar*).
   - **`F2_TYPED_MARKDOWN`:** reconstrucción adaptativa en bloques numerados (`## Objetivo`, `## Idea 1..k`, `## Hipótesis 1..k`, `## Argumento / Evidencia`, `## Subtareas`, `## Restricciones y Prohibiciones`, `## Preguntas abiertas`), omitiendo cualquier sección vacía y aplicando *passthrough* en dictados simples `<30` palabras.
   - **`F3_XML_SEMANTIC`:** etiquetas semánticas anidadas (`<goal>`, `<idea id="I1">`, `<hypothesis id="H1">`, `<argument for="H1">`, `<constraint>`, `<prohibition>`, `<open_question>`) para agentes y modelos frontera.
   - **`F4_COMPACT_SPEC`:** ficha ultracompacta con prefijos (`[OBJ]`, `[IDEA-1]`, `[HIP-1]`, `[ARG-1->H1]`, `[RESTR]`, `[NO]`, `[DUDA]`) orientada a minimizar tokens de entrada sin perder jerarquía explícita.

## Consecuencias
- **Rigor causal limpio:** cualquier diferencia entre `F1`, `F2`, `F3` y `F4` en Puerta 2 se debe **100% al formato de reconstrucción** y no a diferencias de extracción ni a omisiones.
- **Adaptación automática al dictado:** no fuerza `Hipótesis 1` en una orden simple ni aplasta una lluvia de ideas compleja en un párrafo; en dictados cortos fluidos preserva *passthrough*.
- **Interacción con Puerta 2:** permite medir empíricamente `F2/F3/F4 vs F1_CLEAN_PROSE` además de `vs A0_RAW`, separando resultados entre tier local/medio y tier frontera.
