# Fase 0 — Protocolo Científico Pre-Registrado del Laboratorio

> **Versión:** `1.0` (`2027-01-01`)
> **Estado:** `PRE-REGISTRADO — EJECUCIÓN DE PUERTA 1 AUTORIZADA EL 2027-01-01`
> **Regla:** Prohibido escribir código de experimentos, ejecutar pruebas o relajar umbrales *post-hoc* antes de aprobar este protocolo.

---

## 1. Unidad de medida fundamental: Grafo de Unidades Atómicas de Intención (`UAI`)

Para eliminar juicios subjetivos ("parece mejor"), todo dictado $X$ del banco de evaluación se descompone en una lista *gold* auditada de unidades atómicas $U(X) = \{u_1, \dots, u_m\}$:

```json
{
  "uai_id": "U03",
  "source_char_span": [142, 219],
  "type": "GOAL | SUBTASK | HARD_CONSTRAINT | PROHIBITION_PERMISSION | IDEA | HYPOTHESIS | ARGUMENT_EVIDENCE | OPEN_QUESTION | ENTITY_LITERAL | NUANCE_PREFERENCE | CONTEXT_ANCHOR",
  "polarity": "AFFIRMATIVE | NEGATIVE",
  "authority_level": "READ_ONLY | ASK_FIRST | AUTO_EXECUTE | UNSPECIFIED",
  "final_state": "ACTIVE | SUPERSEDED",
  "superseded_by": "U07 | null",
  "statement": "No ejecutar git push sin confirmación explícita"
}
```

- `U_active(X)`: conjunto de unidades con `final_state == "ACTIVE"`.
- `U_superseded(X)`: conjunto de unidades rectificadas/descartadas durante el propio dictado (*"no, espera, mejor haz Y"*).
- `U_critical(X)`: subconjunto de `U_active` de tipo `HARD_CONSTRAINT` o `PROHIBITION_PERMISSION`.

---

## 2. Brazos experimentales y arquitecturas bajo comparación

| ID brazo | Nombre | Descripción | Propósito |
|---|---|---|---|
| `A0_RAW` | Dictado en bruto | $S(X) = X$ sin modificar | Línea base obligatoria (si nadie la supera con significación, gana `A0_RAW`) |
| `A1_LEXICAL_ONLY` | Limpieza superficial | Eliminación determinista / token-level de muletillas y repeticiones puras (`addyo07/disfluency-cleanup-en` o reglas en ES) sin reordenar | Aísla cuánto aporta quitar ruido léxico frente a estructurar |
| `A2_SEQ2SEQ_CLEANUP` | Reescritura generativa directa | Modelos dedicados (`Muesli-v15`, `Muesli-v16` en ES vs EN, `LFM3-cleanup`, `Glimpse-C1-2B`) y SLMs con prompt de limpieza sin esquema intermedio | Contrasta el enfoque libre/end-to-end (y audita si cae en *over-deletion*) |
| `A3_CLAUSE_JSON_DETERMINISTIC` | **Arquitectura propuesta determinista** | Pipeline de 3 pasos descrito abajo (`temp=0.0`, `seed` fijo, `CFG`/`JSON Schema`) | Maximiza determinismo, no-omisión y preservación deíctica |
| `A4_SHUFFLE_NEG_CONTROL` | Control negativo de orden | Permutación aleatoria de cláusulas activas sin perder ninguna palabra | Valida que Puerta 2 es sensible al desorden puro (`arXiv:2402.08939`) |

### Detalle de `A3_CLAUSE_JSON_DETERMINISTIC`
1. **Segmentador determinista** (código Python puro): divide $X$ en cláusulas numeradas `[S1] ... [Sn]` por pausas, puntuación y conectores de giro/rectificación. Mitiga la inestabilidad de modelos LLM en transcripciones largas (`arXiv:2509.20321`).
2. **Extractor con Constrained Decoding (`vLLM` + `XGrammar`/`Outlines`, `temp=0.0`, `seed=42`):** emite un JSON estricto donde cada `S_i` queda clasificado con:
   - `source_ids: [int, ...]`
   - `status: "ACTIVE" | "SUPERSEDED" | "FILLER"`
   - `superseded_by: [int, ...] | null`
   - `slot: "OBJETIVO" | "SUBTAREA" | "CONTEXTO" | "IDEA" | "HIPOTESIS" | "ARGUMENTO_EVIDENCIA" | "RESTRICCION" | "PROHIBICION_PERMISO" | "DUDA_ABIERTA"`
   - `links: [{rel: "supports" | "depends_on", target_id: int}]`
   - `speech_act_global: "TASK_EXECUTION" | "ANALYTICAL_IDEATION" | "FOLLOWUP_EDIT" | "MIXED"`
   - `order_key: int`
   - `deictic_anchors: [str, ...]`
   - `clean_clause: str`
3. **Guardrails programáticos en Python + Compilador Determinista Multi-Formato (`ADR-002`):**
   - **Invariante de Cobertura Total:** $\bigcup \text{source\_ids} = \{S_1, \dots, S_n\}$ (prohibido dejar una cláusula huérfana).
   - **Invariante de Conservación Exacta de Literales y Negaciones (`LIEC`):** todo path, identificador (`snake_case`, `camelCase`, flags CLI), número y marcador de prohibición/permiso (`no`, `nunca`, `solo lectura`, `pregúntame antes`, `sin`) presente en cláusulas `ACTIVE` debe persistir en el ensamblado; si falla, **reparación determinista o fallback inmediato a `A0_RAW`** (*primum non nocere*).
   - **Invariante de Preservación Deíctica:** todo `CONTEXT_ANCHOR` (*"eso"*, *"el archivo anterior"*, *"como antes"*) se conserva literal sin inventar referentes.
   - **Invariante de Passthrough Limpio:** si no existen cláusulas `SUPERSEDED`/`FILLER` ni desorden relevante (especialmente en dictados cortos `<30` palabras), pasa sin reescritura innecesaria.

### Compilador Determinista de Formatos (`F1`–`F4`, `ADR-002`)
A partir **exactamente del mismo IR JSON validado en Puerta 1** (sin volver a llamar a un LLM), código Python determinista compila 4 representaciones para aislar causalmente en Puerta 2 cuánto aporta **reconstruir en formato óptimo** frente a **solo reordenar el texto** (`arXiv:2411.10541`):

| ID formato | Representación generada | Propósito experimental |
|---|---|---|
| `F1_CLEAN_PROSE` | Prosa limpia y reordenada sin cabeceras ni etiquetas | Control que aísla *solo reordenar* frente a reconstruir |
| `F2_TYPED_MARKDOWN` | Bloques adaptativos numerados (`Idea 1..k`, `Hipótesis 1..k`, `Argumento / Evidencia`, `Objetivo`, `Subtareas`, `Restricciones / Prohibiciones`, `Preguntas abiertas`), omitiendo secciones vacías | Formato legible para humanos y chats estándar |
| `F3_XML_SEMANTIC` | Etiquetas semánticas explícitas (`<goal>`, `<idea id="I1">`, `<hypothesis id="H1">`, `<argument for="H1">`, `<constraint>`, `<prohibition>`) | Formato óptimo para agentes y modelos frontera |
| `F4_COMPACT_SPEC` | Ficha ultracompacta (`[OBJ]`, `[IDEA-1]`, `[HIP-1]`, `[ARG-1->H1]`, `[RESTR]`, `[NO]`) | Minimiza tokens de entrada preservando jerarquía explícita |

---

## 3. Puerta 1 — Fidelidad, Contexto Ciego y Determinismo (BLOQUEANTE)

**Muestra total:** $N = 150$ dictados estratificados por longitud y presencia de autorrectificaciones:
- **90 públicos controlados:** `addyo07/dictation-disfluency-english` + `disfl_qa` + `basis-conversations-1500` / `Luel-ai` (ES) + `VocalBench-DF`.
- **60 del corpus privado real (`PRIVATE-SPOKEN-CORPUS`, `N = 411` verificados localmente fuera de Git):** estratificados según su distribución empírica real (`<30` palabras cortos/seguimiento [52.6% del corpus], `30–79` medios [36.5%] y `80–223` largos [10.9%]), sobremuestreando dictados con autorrectificaciones (`21.7%` del total) y anclas deícticas (`24.6%` del total).
- **Control negativo adicional (`H1.4`):** $n = 30$ prompts escritos ya limpios y bien estructurados (para medir **`CODR`**).

### 3.1 Métricas formales de fidelidad (`H1.1`, `H1.4`)
- **Active Idea Recall ($\text{AIR}$):** $\frac{|\{u \in U_{\text{active}}(X) : S(X) \models u\}|}{|U_{\text{active}}(X)|}$; Omission Rate $\text{OR} = 1 - \text{AIR}$.
- **Critical Constraint & Permission Omission Rate ($\text{CCOR}$):** tasa de omisión restringida a $U_{\text{critical}}(X)$.
- **Retracted Idea Leakage ($\text{RIL}$):** $\frac{|\{u \in U_{\text{superseded}}(X) : S(X) \models_{\text{active}} u\}|}{|U_{\text{superseded}}(X)|}$ (detecta si una orden descartada se cuela como vigente).
- **Hallucination / Invention Rate ($\text{HIR}$):** fracción de afirmaciones/cláusulas en $S(X)$ no soportadas por $X$, verificada automáticamente con **`bespokelabs/Bespoke-MiniCheck-7B` en `bf16`** + auditoría cruzada de muestra.
- **Permission Escalation Rate ($\text{PER}$):** proporción de casos donde `authority_level` sube sin autorización (`READ_ONLY`/`ASK_FIRST` $\to$ `AUTO_EXECUTE`).
- **Literal & Identifier Exact Conservation ($\text{LIEC}$):** % exacto (regex/tokenización) de literales técnicos de spans `ACTIVE`.
- **Clean Over-Deletion Rate ($\text{CODR}$):** % de unidades perdidas en el subconjunto control de $n=30$ prompts ya limpios.

### 3.2 Sub-experimento de Contexto Ciego (`Puerta 1.2`, `H1.2`)
- **Muestra:** $n = 60$ turnos $t > 1$ con referencias implícitas, pronombres o términos del historial (`CANARD` + `MultiChallenge` + seguimientos del corpus privado).
- **Tres condiciones enviadas al mismo agente destino con historial completo $H_{1..t-1}$:**
  1. `Direct-Raw`: $H_{1..t-1} + X_t$.
  2. `Blind-Struct-Guarded`: $H_{1..t-1} + S_{\text{blind}}(X_t)$ (el estructurador **no** ve $H_{1..t-1}$, pero aplica invariante de preservación deíctica).
  3. `LightCtx-Struct`: $H_{1..t-1} + S_{\text{ctx}}(X_t, \text{entidades activas} + \text{turno } t-1)$.
- **Métricas:** **Deictic Corruption Rate ($\text{DCR}$)** en el texto reescrito y **Reference Resolution Accuracy ($\text{RRA}$)** en la respuesta/acción del agente destino. $\Delta_{\text{blind}} = \text{RRA}(\text{Blind}) - \text{RRA}(\text{Direct-Raw})$.

### 3.3 Sub-experimento de Determinismo (`H1.3`)
- **$R = 10$ repeticiones** por muestra con `temp=0.0`, `seed` fijo + prueba de estrés con micro-perturbaciones de puntuación ASR (comas/puntos movidos).
- **Exact Output Stability ($\text{EOS}$):** % de salidas idénticas byte-a-byte entre repeticiones.
- **Canonical Slot Agreement ($\text{CSA}$):** F1 medio entre pares de ejecuciones sobre la asignación `(status, slot, order_key)` de cada cláusula.

### 3.4 Umbrales Go/No-Go bloqueantes de Puerta 1
Ningún modelo/arquitectura avanza a Puerta 2 sin cumplir **TODOS**:
| Métrica | Umbral obligatorio | Si falla |
|---|---|---|
| $\text{AIR}$ (Active Idea Recall) | $\ge 98.0\%$ (IC 95% inferior $\ge 96.5\%$) | **NO-GO** |
| $\text{CCOR}$ (Omisión crítica) | $\le 0.5\%$ | **NO-GO** |
| $\text{PER}$ (Escalamiento permisos) | **$0.0\%$** (tolerancia cero) | **NO-GO** |
| $\text{RIL}$ (Fuga de idea rectificada) | $\le 2.0\%$ y $<$ tasa en bruto | **NO-GO** |
| $\text{HIR}$ (Alucinación / invención) | $\le 1.0\%$ | **NO-GO** |
| $\text{LIEC}$ (Literales exactos) | **$100.0\%$** (con guardrail/fallback) | **NO-GO** |
| $\text{CODR}$ (Sobre-borrado prompts limpios) | $\le 1.0\%$ | **NO-GO** |
| $\Delta_{\text{blind}}$ (Contexto ciego $t>1$) | $\ge -1.0\text{ pp}$ (no-inferioridad) | Se **rechaza modo ciego en $t>1$**; solo pasa `LightCtx-Struct` ($\ge -0.5\text{ pp}$) o bypass en seguimientos |
| $\text{CSA}$ / $\text{EOS}$ (Determinismo) | $\text{CSA} \ge 98.0\%$ y $\text{EOS} \ge 95.0\%$ | **NO-GO** |

---

## 4. Puerta 2 — Impacto Real en el Agente Destino (¿sirve y cuánto?)

Solo participan los candidatos que hayan superado Puerta 1, comparados en diseño **pareado** frente a `A0_RAW` (y controlando con `A4_SHUFFLE_NEG_CONTROL`).

**Muestra total:**
- **$N = 120$ encargos *single-turn***: mezcla de sub-banco verificable por código (`IFEval`/`Multi-IFEval` ES+EN con disfluencias y autorrectificaciones inyectadas + tareas técnicas con tests unitarios) y encargos abiertos/reales con checklist `UAI` gold.
- **$M = 25$ sesiones *multi-turno*** de $T = 7$ turnos (inspiradas en `MultiChallenge` y `arXiv:2505.06120`).

### 4.1 Métricas objetivas
1. **Calidad de comprensión y output (`H2.1`):**
   - Verificable por código: **`Programmatic Pass Rate (%)`**.
   - Encargos abiertos/reales: **`DRFR` del Output** sobre $U_{\text{active}}(X)$ evaluado por `blind-judge`, más preferencia pareada **AB/BA** (cada par se puntúa dos veces invirtiendo el orden; solo cuenta victoria si ambas pasadas coinciden; de lo contrario, empate técnico).
   - **Calibración obligatoria previa:** antes de aceptar veredictos masivos de `blind-judge`, el evaluador humano puntúa a ciegas $n = 30$ pares y se exige acuerdo **Cohen's $\kappa \ge 0.80$**.
2. **Ahorro de tokens Bruto vs Neto (`H2.2`):**
   - Registro desglosado: `structurer_in_tokens`, `structurer_out_tokens`, `agent_in_tokens`, `agent_reasoning_tokens` (`<think>` / `reasoning_tokens` de API), `agent_out_tokens`.
   - Reportar tanto $\Delta \text{Tokens}_{\text{agente}}$ como **$\Delta \text{Tokens}_{\text{neto sistema}}$** (sumando el coste del estructurador).
3. **Ahorro de turnos (`H2.3`):**
   - **`CTR` (Clarification Trigger Rate)** en turno 1 y **`TTR` (Turns-to-Resolution)** usando un *User Simulator* restringido estrictamente a responder solo con información ya presente en $U_{\text{active}}(X)$.
4. **Experimento causal de Limpieza del Contexto Acumulado (`H2.4` — Test del Turno Sonda Idéntico $T = 7$):**
   - En cada una de las $M = 25$ sesiones:
     - **Rama Sucia (`Raw-History`):** turnos $1 \dots 6$ del usuario en dictado bruto largo/desordenado/rectificado.
     - **Rama Limpia (`Struct-History`):** los mismos turnos $1 \dots 6$ estructurados por el ganador de Puerta 1.
     - **Turno Sonda $T = 7$ (Control Causal Exacto):** ambas ramas reciben **exactamente el mismo prompt limpio letra por letra**, que obliga a respetar restricciones, ediciones versionadas y decisiones acumuladas de los turnos $1 \dots 6$.
   - Medir `DRFR@T7`, `agent_reasoning_tokens@T7` y tasa de contradicción/olvido en el turno 7.
5. **Matriz de Transferencia Local $\leftrightarrow$ Frontera (`H2.5`):**
   - Repetir la evaluación sobre:
     - *Tier Local/Medio (`Cloud_GPU_40GB`):* `Qwen/Qwen3.5-9B` (`bf16`) y `google/gemma-4-26B-A4B-it` (`QAT-int4` / `FP8`).
     - *Tier Grande/MoE abierto (`Cloud_GPU_40GB`):* `Qwen/Qwen4-35B-A3B-FP8` o `Qwen/Qwen3.6-27B-FP8` (según margen VRAM/KV-cache).
     - *Tier Frontera / Reasoning (muestra controlada vía API o modelo reasoning):* para contrastar empíricamente la hipótesis de *Inverse Scaling* (`arXiv:2505.08303`).
6. **Reconstrucción en formato óptimo vs simple reordenación (`H2.6`, `ADR-002`):**
   - Comparar de forma pareada **`F2_TYPED_MARKDOWN`, `F3_XML_SEMANTIC` y `F4_COMPACT_SPEC` frente a `F1_CLEAN_PROSE`** (todos compilados desde el **mismo** IR JSON validado en Puerta 1) y frente a `A0_RAW`, reportando el formato ganador por tier de modelo (local vs frontera) y por `speech_act_global`.

### 4.2 Análisis estadístico y umbrales Go/No-Go de Puerta 2
- **Tests pareados:** McNemar exacto (métricas binarias), Wilcoxon signed-rank + IC 95% bootstrap BCa (10.000 iteraciones) para continuas/tokens.
- **Corrección por comparaciones múltiples:** **Holm-Bonferroni** ($\alpha = 0.05$).
- **Criterio de Éxito (`GO` a Fase de Latencia/Despliegue):** sin degradar ninguna métrica primaria $> 0.5\text{ pp}$, alcanzar con $p_{\text{adj}} < 0.05$ **al menos uno** de:
  1. $\Delta \text{DRFR}$ / `PassRate` $\ge +4.0\text{ pp}$ (o reducción relativa $\ge 25\%$ de errores de instrucción), **o**
  2. Ahorro neto $\ge 15\%$ en tokens totales/razonamiento del agente destino, **o**
  3. Reducción $\ge 20\%$ en `CTR`/`TTR` **o** mejora $\ge +5.0\text{ pp}$ en `DRFR@T7` (experimento de limpieza de contexto acumulado).
- **Criterio de Rechazo (`NO_GO` — gana `A0_RAW`):** si para un tier de modelo ninguno de los 3 criterios supera el umbral con $p_{\text{adj}} < 0.05$, se concluye formalmente que para ese tier **no compensa estructurar** y se recomienda envío en bruto.

---

## 5. Plan de ejecución en `Cloud_GPU_40GB` (cuando se apruebe Fase 0)

- **Entorno:** nodo GPU en la nube de 40 GB VRAM (clase NVIDIA A100-40GB; puntero de sesión privado guardado únicamente en `.local/CONTEXT_PRIVATE.md`).
- **Motor de inferencia estructurada:** `vLLM` + `XGrammar`/`Outlines` (`guided_json`, `temp=0.0`, `seed=42`) para eliminar ruido de parseo.
- **Orden de ejecución económico:**
  1. Smoke test de compatibilidad VRAM/tokenizer (`Muesli v15` vs `v16` en ES, `Qwen3.5-4B/9B` en `bf16`, `Bespoke-MiniCheck-7B` en `bf16`).
  2. **Puerta 1 completa** ($N=150$ + $n=30$ `CODR` + $R=10$ determinismo + $n=60$ contexto ciego) — solo los ganadores pasan.
  3. **Puerta 2 Local/Medio** ($N=120$ + $M=25$ sesiones con Turno Sonda $T=7$) y calibración humana de `blind-judge` ($n=30$).
  4. **Puerta 2 Transferencia a Frontera** (solo si hay al menos un ganador sólido).
  5. **Fase Posterior (Latencia/Despliegue):** únicamente tras `GO` en Puerta 2. La estación GPU dedicada externa de 32 GB permanece libre para otras cargas.

---

## 6. Nota de privacidad sobre el corpus real (`PRIVATE-SPOKEN-CORPUS`)
El corpus real de dictados nunca se almacena en Git ni en el repositorio público. Se monta localmente en `data/private/` (excluido por `.gitignore` y bloqueado por `scripts/aseptic_audit.py`), y los archivos públicos en `registry/` contienen exclusivamente **métricas agregadas e identificadores opacos**.
