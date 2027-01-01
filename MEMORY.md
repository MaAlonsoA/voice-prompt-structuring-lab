# MEMORY.md — Estado vivo del proyecto

> **Última actualización:** `2027-01-01`
> **Fase actual:** **Piloto v2 de Puerta 1 terminado. Resultado inconcluso. Puerta 2 bloqueada.**

## 1. Estado de las puertas
| Fase / Puerta | Estado | Criterio / Nota |
|---|---|---|
| **Fase 0** (Investigación SOTA en vivo + Protocolo + Memoria + Blindaje Público) | `DONE` | Completada el `2027-01-01`. Presentación HTML descargable disponible en `docs/presentacion-fase-0.html`. |
| **Puerta 1** (Fidelidad, Contexto Ciego, Determinismo) | `PILOT_INCONCLUSIVE` | Ocho configuraciones puntuadas en 150 dictados y 30 controles. Cinco condiciones en 60 seguimientos. Ninguna alternativa acredita todos los requisitos. Mantener el bruto por defecto. |
| **Puerta 2** (Impacto real, Ahorro tokens/turnos, Contexto acumulado, Local↔Frontera) | `BLOCKED_BY_GATE_1` | Solo se ejecuta con candidatos que superen TODOS los umbrales Go/No-Go de Puerta 1. |
| **Fase Posterior** (Latencia y Despliegue en producción) | `DEFERRED` | No restringir latencia hasta demostrar valor real en Puerta 2. |

## 2. Recursos e infraestructura registrada
- **Repositorio GitHub (público, aséptico):** `https://github.com/MaAlonsoA/voice-prompt-structuring-lab`
- **Nodo primario de experimentación (`Cloud_GPU_40GB`):** GPU en la nube de **40 GB VRAM** (clase A100-40GB). Puntero privado de sesión almacenado únicamente en `.local/CONTEXT_PRIVATE.md` (ignorado por Git).
  - Capacidad prevista para Puerta 1/2: 1.7B–14B en `bf16` puro sin ruido de cuantización; `bespokelabs/Bespoke-MiniCheck-7B` en `bf16` (~15 GB VRAM); MoEs/grandes `Qwen4-35B-A3B-FP8`, `Qwen3.6-35B-A3B-FP8`, `Qwen3.6-27B-FP8`, `google/gemma-4-26B-A4B-it` y `google/gemma-4-31B-it` en `FP8`/`QAT-4bit` con `vLLM` + `XGrammar`/`Outlines`.
- **Nodo local (`Local_Apple_Silicon_16GB`):** Apple M4, 16 GB RAM unificada (Git, auditoría aséptica, validaciones deterministas Python, smoke tests ligeros MLX).
- **Nodo reserva (`External_GPU_32GB`):** estación dedicada externa reservada para otras cargas de producción; no utilizada en este estudio salvo respaldo excepcional.

## 3. Decisiones cerradas (`ADR-001` y `ADR-002`)
1. Arranque *clean-room* desde cero sin leer ni reutilizar prototipos locales previos externos al repositorio.
2. Evaluación objetiva basada en grafo de **Unidades Atómicas de Intención (`UAI`)**, métrica **DRFR**, verificación de entailment (`Bespoke-MiniCheck-7B`), pruebas deterministas programáticas y evaluación pareada a doble ciego **AB/BA** (calibración humana $\kappa \ge 0.80$).
3. Arquitectura candidata principal de máximo determinismo (`A3_CLAUSE_JSON_DETERMINISTIC`): segmentación determinista `[S1..Sn]` + extracción con Constrained Decoding (`CFG` / `JSON Schema`, `temp=0.0`) a **IR semántico tipado** (`Objetivo`, `Subtarea`, `Idea`, `Hipótesis`, `Argumento/Evidencia`, `Restricción`, `Prohibición`, `Duda abierta` + enlaces `supports`/`depends_on`) + guardrails + **Compilador Determinista Multi-Formato** (`F1_CLEAN_PROSE`, `F2_TYPED_MARKDOWN`, `F3_XML_SEMANTIC`, `F4_COMPACT_SPEC`, **`ADR-002`**, hipótesis **`H2.6`**). Total: **10 hipótesis pre-registradas (`H1.1`–`H2.6`)**.
4. Blindaje de privacidad en 4 capas para publicación abierta (`SECURITY_AND_PRIVACY.md`): `.gitignore` + `scripts/aseptic_audit.py` (hashes SHA-256 Zero-Knowledge + regex + validación CSV) + hooks `pre-commit`/`pre-push` + plantilla CI (`ci/aseptic-audit.yml`, pendiente de mover a `.github/workflows/` con scope `workflow`).

## 4. Hallazgos críticos heredados de Fase 0 (evitan errores antes de programar)
- **`FND-001` (`arXiv:2509.20321`):** Modelos generativos y de razonamiento sufren *over-deletion* sistemático al limpiar habla y pierden estabilidad en transcripciones largas sin segmentación previa $\to$ obliga a incluir control `CODR` y segmentación `[S1..Sn]`.
- **`FND-002` (`ModernBERT-disfluency`):** Clasificadores ligeros de tokens aciertan en muletillas (`FP F1 = 0.994`), pero colapsan en autorrectificaciones (`RV F1 = 0.315`) $\to$ no bastan por sí solos para resolver cambios de intención.
- **`FND-003` (`Muesli v16` vs `v15`):** `Muesli-HQ/qwen35-2b-muesli-cleanup-v16-mlx-8bit` poda el vocabulario de Qwen3.5 de `248,320 -> 65,536` tokens en inglés (con byte-fallback UTF-8). Ambas fichas declaran inglés. La v16 combina cambios de pesos y de vocabulario, por lo que la comparación de versiones no aísla la poda.
- **`FND-004` (`PRIVATE-SPOKEN-CORPUS`, `N = 411`):** El corpus hablado real está disponible localmente fuera de Git (mediana `28` palabras, media `38.2`, p90 `81`, máx `223`; `52.6% <30` palabras, `36.5%` `30–79`, `10.9%` `80–223`). **`21.7%` (89/411)** incluyen marcadores explícitos de autorrectificación y **`24.6%` (101/411)** incluyen anclas deícticas al contexto previo, confirmando la criticidad de Puerta 1.2 (Contexto Ciego) y de un *passthrough* limpio para dictados cortos.

## 5. Seguimiento del piloto de Puerta 1

- Se recuperaron 27 posibles historias previas para 374 dictados elegibles. El banco de contexto usa 20 pares y 40 casos públicos. La coincidencia automática requiere validación.
- Los intentos previos constan en `EXP-P01` a `EXP-P07`, incluidos los abortos de ingesta, contexto, esquema y CUDA. Sus SHA identifican la base de trabajo. El código ejecutado estaba sin confirmar.
- La extracción usa prefijo JSON en varios brazos y gramática obligatoria en uno. La tasa de estructuras válidas describe configuraciones completas. Es insuficiente para inferir fidelidad.
- Se conservaron los umbrales originales. Quedan pendientes la calibración del evaluador y las comprobaciones confirmatorias. Los resultados negativos del piloto no demuestran que el bruto sea superior.
- El análisis de agrupación identificó 36 diálogos para las 40 preguntas públicas y 18 ventanas de historial para los 20 turnos privados. La independencia privada sigue sin verificar. Qwen 4 cambió solo 18 de 60 turnos, todos privados. Ver [piloto v2](docs/puerta-1-piloto-v2.md).
- [ADR-003](docs/decisions/ADR-003-potencia-y-confirmacion.md) propone una confirmación aparte con cálculo de potencia, sin relajar umbrales. Es una propuesta posterior al inicio del piloto, pendiente de aprobación. El conjunto de confirmación no se ha abierto.
- El primer intento de puntuación de `EXP-P14` falló en la caché de generación del verificador, después de completar las ocho configuraciones. Se verificaron los emparejamientos. La recuperación usa una sola pasada de clasificación y exporta los recuentos pareados.
- El intento de puntuación independiente de `EXP-P15` agotó la memoria con lotes de 16. Se redujo el lote a cuatro en la clasificación y se añadió una auditoría de denominadores. No se completó ninguna puntuación parcial utilizable.
- Se abortó la clasificación de `EXP-P16` tras comprobar la fragmentación de etiquetas de MiniCheck. [ADR-004](docs/decisions/ADR-004-tokenizacion-del-verificador.md) fija la lectura del vocabulario original y los controles sintéticos. Solo siete entradas públicas activan la regla de permisos y ninguna privada.
- La prueba funcional detuvo `EXP-P19` antes de puntuar el banco. `EXP-P20` identificó frecuencias posicionales no inicializadas. Se añadió la validación del vector en cada capa con la revisión oficial fijada.
- La revisión `6b445d1` superó los controles de tokenización, identidad y contradicción tras restaurar las frecuencias en 32 capas. La puntuación de `EXP-P21` terminó sin regenerar respuestas. Se verificaron los [agregados](registry/gate1_pilot_v2.json) y los emparejamientos de las ocho configuraciones. Se detectó y corrigió un desbordamiento de McNemar al aumentar la muestra. Las 1.891 combinaciones de discordancias posibles para 60 turnos dan el mismo resultado que antes.
- Las tasas de fidelidad de `EXP-001` a `EXP-008` tienen errores de medición. Al devolver el texto intacto, el evaluador señaló como perdidas 10 de las 59 unidades limpias y como carentes de respaldo 142 de 391 fragmentos del bruto. Son falsas alarmas del procedimiento. El piloto no acredita conservación de permisos en el estrato privado. `EXP-P22` verificó las tasas mecánicas y la inclusión de literales retirados en el indicador.
- En `EXP-009` el formato A3 con 9B fue estable en 30/30 entradas a lo largo de diez repeticiones. Faltan el orden, la comparación de todas las parejas y las perturbaciones. En `EXP-010` a `EXP-014`, el bruto y el estructurador Qwen 4 dieron 6/60 concordancias cada uno, con dos discordancias en cada dirección. La concordancia automática no certifica el referente correcto.

## 6. Continuación de Puerta 1

[ADR-005](docs/decisions/ADR-005-diagnosticos-puerta-1.md) fija la auditoría de identidad del verificador, la prueba de repetibilidad completa y el estrés de puntuación de H1.3 antes de obtener los desgloses. Se conserva el banco del piloto y se mantienen sus umbrales. La autorización se limita a Puerta 1.

La [auditoría de identidad](docs/puerta-1-auditoria-identidad.md) terminó en `EXP-P23` y `EXP-P24`. MiniCheck rechazó 4/59 unidades limpias y 83/391 fragmentos del bruto frente a sí mismos. Los 16 recuentos de fidelidad y los cinco de contexto se reprodujeron en el orden original. Al reagrupar las entradas hubo variación de hasta cuatro unidades aceptadas. No se han reemplazado los resultados originales.

La comprobación de H1.3 se inició con Qwen 4 en la revisión `f1e6ab8` sobre 150 entradas. Hay 96 elegibles para la perturbación de puntuación. Se fija una semilla de 42 y un máximo de 900 tokens para la extracción A3 y la reescritura libre en cada modelo. El análisis compara diez salidas por entrada y separa el paso directo previo de la devolución del original tras una llamada. La prueba de puntuación añade una copia de control en cada orden. Solo se exportarán recuentos agregados.

Se verificaron los archivos públicos de [Multi-IF](https://huggingface.co/datasets/facebook/Multi-IF), [IFEval](https://huggingface.co/datasets/google/IFEval), [Audio MultiChallenge](https://huggingface.co/datasets/ScaleAI/audiomc) y [RECAP](https://huggingface.co/datasets/megagonlabs/recap) el 2027-01-01. El [inventario reproducible](scripts/count_public_banks.py) cuenta 516 filas españolas de Multi-IF relacionadas con 287 claves de IFEval. Al cruzar las 35 tareas IFEval del piloto se detectaron 18 claves compartidas. Quedan 269 claves candidatas. Ver [inventario de fuentes](docs/fuentes-y-tamano-efectivo.md) y [recuentos](registry/public_bank_counts.json). No se han utilizado estas fuentes adicionales para generar nuevas respuestas.

[ADR-006](docs/decisions/ADR-006-pruebas-de-los-indicadores.md) fija comprobaciones unitarias sobre los indicadores de permisos, literales y referencias del piloto. Se extrajeron las funciones originales a un módulo sin GPU comprobando que su cuerpo es idéntico al de la revisión del piloto. En [EXP-P26](docs/puerta-1-limites-de-las-reglas.md) las reglas aceptaron una sustitución numérica parcial y un intercambio de permisos. [ADR-007](docs/decisions/ADR-007-auditoria-de-coincidencias.md) fija la búsqueda de coincidencias dudosas sobre las respuestas congeladas. Los ejemplos sintéticos no estiman incidencia real.

En EXP-P27 no se observaron discrepancias de límites en los literales aceptados de los ocho brazos. La reescritura libre conservó una única ancla por subcadena parcial entre ocho reconocidas. En el bloque de puntuación estructurada de Qwen 4 ya completado hay 26/96 originales con palabras distintas en las dos presentaciones del control. Hay 17/96 contrastes estables bajo la definición estricta de ADR-005. La serie completa se recoge en EXP-P31. [ADR-008](docs/decisions/ADR-008-concurrencia-y-estabilidad.md) contrasta si la ejecución con una sola petición simultánea cambia la repetibilidad, sin cambiar el modelo.

El bloque de puntuación de reescritura libre con Qwen 4 tiene 82/96 controles inestables en palabras y cero cambios atribuibles bajo la definición estricta. La inestabilidad limita la interpretación de ese cero. El [cruce de concurrencia](src/eval/concurrency_replay.py) está implementado para una misma instancia del motor. El nodo en la nube consume unidades de cómputo mientras está activo, aunque no use API de inferencia. Ejecutar los trabajos por separado.

[ADR-009](docs/decisions/ADR-009-muesli-es-en.md) especifica la prueba local de compatibilidad MLX v15/v16. EXP-P28 se detuvo antes de generar y se corrigió la distinción entre fin de turno y fin de documento. En [EXP-P29](docs/puerta-1-rectificaciones-mlx.md) las dos versiones reprodujeron todas las secuencias numéricas esperadas en ambos órdenes. Una plantilla, 12 situaciones, 192 estímulos y 768 generaciones. En español, v16 usó un 16,52 % más de tokens de entrada del limpiador. Sin inferencia de equivalencia ni estimación del coste del agente.

[ADR-010](docs/decisions/ADR-010-nuevas-hipotesis.md) agrupa cinco [propuestas exploratorias](registry/research_leads.csv). La prioridad es comparar copiado y generación con una misma clasificación una vez calibrado el verificador. Después, separar rectificación de mención, alcance de permisos y colisiones entre historiales. Las nuevas intervenciones quedan fuera de las diez hipótesis originales hasta que el investigador las apruebe.

[ADR-011](docs/decisions/ADR-011-lectura-estabilidad.md) aclara el ajuste de los dos contrastes exploratorios de repetición y los controles de integridad. Se redactó con resultados parciales de Qwen 4. Las rondas de una misma entrada no aumentan el tamaño de muestra.

El investigador autorizó el desarrollo de [ADR-012](docs/decisions/ADR-012-calibracion-es.md). Fijar 300 situaciones en español, seis variantes y dos órdenes. Comparar el lector de relaciones con el verificador histórico. La autorización de R1 depende del rendimiento del lector principal. La revisión humana de 30 pares se recoge por separado sin simular sus etiquetas. Las demás extensiones de ADR-010 y la confirmación de ADR-003 siguen pendientes.

Se congeló el [diseño del banco](registry/gate1_es_design.json) de 30 escenarios por diez formas de dictado. [El generador](src/eval/spanish_bank.py) produce los casos a partir de claves independientes de la redacción. Los cuatro cruces de objeto corregido y autorizado aparecen 75 veces cada uno. La huella cubre las 1.800 versiones, sus referencias y las alteraciones. Las otras dos huellas fijan el orden de lectura y la selección de los 30 pares humanos antes de puntuar.

EXP-P30 reprodujo las tres huellas de diseño. El [formulario offline](docs/revision-ciega-es.html) contiene 30 pares sintéticos sin claves y genera un código local tras la revisión. El [programa de concordancia](src/eval/spanish_review.py) comprueba la serie, las 30 decisiones y los casos de κ indefinido. Conservar todo código de un revisor fuera de Git y publicar únicamente concordancias y tablas agregadas. Una duda deja κ pendiente.

El [lector de relaciones](src/eval/relations.py) y el [ejecutor de calibración](src/eval/spanish_calibration.py) se fijaron antes de ejecutar inferencias sobre el banco. Lote de diez y prefijo de array para el lector. Cuatro afirmaciones por documento para el verificador histórico. La clave del lector se aplica después de obtener las respuestas. Se registra por separado la localización exacta del defecto y la coincidencia del estado completo. Se bloquean archivos de respuestas individuales y códigos del formulario en la auditoría.

Validar los informes con los comprobadores de [estabilidad](scripts/verify_stability_report.py) y [calibración](scripts/verify_spanish_calibration.py). En las dos series de ADR-005 el [recuento de firmas](scripts/verify_stability_state.py) permite recalcular los resultados en el nodo de origen sin trasladar datos por entrada. El cruce de ADR-008 no guarda ese estado.

[ADR-013](docs/decisions/ADR-013-comparacion-condicional.md) fija la comparación condicional de R1 antes de observar la calibración. El campo textual cambia tras una única verificación común. Las dos ramas comparten la ruta de retorno al bruto y se registran las discordancias del lector en entradas idénticas. Solo ejecutar si se cumplen todos los criterios de ADR-012.

[EXP-P31](docs/puerta-1-estabilidad.md) terminó las 24 etapas sin reanudación. Qwen 4 con hasta cuatro peticiones simultáneas obtuvo EOS de 82/150 y CSA de 92,96 %. Incumple ambos requisitos de H1.3. De las 98 entradas con consulta, 30 dieron idéntico texto y siete mantuvieron siempre la entrada. En las 21 largas, tres fueron idénticas. La reescritura libre coincidió en 1/150. El recuento independiente cotejó las diez rondas y las tablas pareadas en el nodo autorizado. Confirmar por separado el cruce de concurrencia y la réplica con 9B.

Se consultaron en vivo las dos distribuciones preparadas para exportación de [OpenAssistant 2](https://huggingface.co/datasets/OpenAssistant/oasst2/tree/179dd21fc55192153d94adb0e0ce8f69e222bf75) el 2027-01-01. El [inventario de seguimientos en español](scripts/count_spanish_histories.py) coteja árboles desde la raíz y mensajes desde la hoja. En el archivo anidado se debe tomar la clave del árbol contenedor porque el campo del nodo está vacío. El archivo tabular sirve de control. Solo se cuentan familias candidatas, sin inferencias nuevas sobre ellas.

En EXP-P32 las dos representaciones públicas de OpenAssistant 2 coinciden. Hay 4.858 seguimientos válidos en 1.357 árboles. De ellos, 212 turnos de al menos 80 palabras se agrupan en 181 árboles, sin casos largos con el mismo identificador en todos los turnos de usuario. Contar por raíz y separar del habla espontánea.

[EXP-P33](docs/puerta-1-calibracion-es.md) bloquea R1. En las 1.800 versiones del piloto de desarrollo hubo 507 desacuerdos, sin respuestas inválidas ni truncadas. La localización exacta de prohibiciones omitidas fue de 99/300, con estado exacto en 44. El lector incumple los siete requisitos de ADR-012 y deja ocho de los 30 pares de revisión sin resolver. No ejecutar el segundo banco de ADR-013. No modificar los criterios ni sustituir al lector principal por el control histórico.

[ADR-014](docs/decisions/ADR-014-diagnostico-orden-lector.md) fija el diagnóstico de los 507 desacuerdos con el mismo lector y los mismos 300 casos. Separar el orden de los objetos de la colocación en lotes. Conservar la decisión de EXP-P33 cualquiera que sea el resultado.

El [diagnóstico de orden](src/eval/reader_order.py) verifica las huellas del banco, del código del lector y del informe de EXP-P33 antes de ejecutar. Un lector ficticio que ignora el orden de consulta confirma que el análisis distingue un intercambio completo de objetos de un cambio de lote. El diagnóstico no emite decisiones individuales.

El [verificador del cruce](scripts/verify_reader_order.py) exige que cuadren las seis comparaciones, las coincidencias por primera mención, la matriz de permisos omitidos y la réplica declarada frente a EXP-P33. Solo permite los recuentos del diseño.

Se verificaron en vivo el 2027-01-01 las fichas del editor de palabras Kirinki v2 y de las seis trazas de AudioAgentBench. [Inventario](scripts/count_audio_traces.py) con revisión y huella de cada archivo de turnos del proyecto público. No se cargan pesos ni audios de estas fuentes.

En EXP-P34 el recuento de [AudioAgentBench](registry/public_audio_traces.json) devuelve 221 turnos en seis guiones y 82 turnos con al menos una llamada requerida. Ningún texto alcanza 80 palabras. Considerar su anotación por estado para una futura propuesta de Puerta 2, sin sumar estos turnos a la muestra de confirmación.

En [EXP-P35](docs/puerta-1-calibracion-es.md), MiniCheck fue estable entre órdenes con cuatro afirmaciones de referencia por lote. Hay 1.127/1.200 localizaciones exactas de defectos y 40/600 falsas alarmas en textos fieles. Las 12 aceptaciones falsas reactivaban una cifra retirada y las 12 usaban la redacción hablada. El control dio un veredicto en los 30 pares reservados para revisión. No sustituir al lector de EXP-P33. Los dos instrumentos tuvieron información diferente.

El [informe interactivo de Puerta 1](docs/resultados-puerta-1.html) contiene cifras agregadas y dos cálculos de planificación. Ejecutar `python3 -m scripts.build_gate1_brief` después de añadir los informes de repetición y `python3 -m scripts.build_gate1_brief --check` antes de publicar. Las fórmulas de tamaño muestral reproducen ADR-003.

El [control de trazabilidad](scripts/check_registry.py) coteja los seis CSV con documentos versionados y revisiones alcanzables desde Git. La entrada de prerregistro EXP-000 es anterior a las corridas y se identifica por su marcador inicial. Los recuentos de filas del registro incluyen diagnósticos, inventarios y ejecuciones abortadas.

Se amplió el [estado del arte](docs/fase-0-estado-del-arte.md) el 2027-01-01 con tres trabajos sobre la atribución de datos a objetos. Distinguir intercambio de valores, actualización del estado y omisión. Las comparaciones de orden no identifican un circuito interno.

En [EXP-P36](docs/puerta-1-calibracion-es.md) se reprodujo EXP-P33. Solo cambiar el orden de consulta altera 502 o 512 de las 1.800 lecturas. Solo cambiar el lote altera 11. En 58 de las 300 omisiones de veto se atribuye permiso en ambas presentaciones originales. El [informe](registry/gate1_es_reader_order.json) pasa las comprobaciones del cruce. No se dispone de etiquetas humanas.

EXP-P37, el intento de cruce de concurrencia de ADR-008, terminó sin dejar resultados verificables. La sesión caducó. Los diagnósticos pendientes sobre el banco original dependen de recuperar su estado sin mover el material privado. No cuentan como réplicas completas.

La [implementación v2](src/eval/object_reader.py) aísla consultas y agrega cuatro campos. El [control independiente de su informe](scripts/verify_object_reader.py) distingue una máscara correcta de un estado equivocado. Una prueba unitaria sustituye todos los silencios por permisos. Los siete controles de máscara admiten ese ejemplo artificial y el requisito de estado lo rechaza.

Las primeras reservas de A100 y L4 para ADR-015 devolvieron HTTP 503 antes de iniciar inferencias. Se intenta otra GPU en la nube con los mismos pesos y precisión. La preparación de la [puntuación](src/eval/transfer_score.py) y el [control de recuentos](scripts/verify_transfer.py) de 600 casos se verificó con duplicados artificiales del banco antiguo. No se ha abierto la transferencia.

El [informe interactivo](docs/resultados-puerta-1.html) permite examinar el cruce de orden y lotes por variante y tipo de discrepancia. Las dos parejas de cada fila reutilizan los mismos textos.

[ADR-016](docs/decisions/ADR-016-respaldo-lector.md) fija una contingencia en MLX antes de iniciar la calibración. Las peticiones de nube han devuelto HTTP 503 en cuatro clases de GPU. Se verificó en vivo la conversión local y se mantendrá una sola precisión durante toda la serie primaria. No se combinan lecturas del mismo caso en distintos motores.

El [ejecutor local](src/eval/local_reader.py) verifica las huellas de los pesos y del banco antes de actuar. Los bloques de 20 presentaciones se guardan bajo el directorio ignorado con la identidad del código. No se exportan los bloques ni la serie de revisión. Probar primero los controles técnicos de equivalencia de prefijo y de orden. Los datos del banco no se usan en ese control.

EXP-P38 se detuvo en la creación de la segunda presentación técnica. La versión fijada de MLX-LM requiere restaurar las capas con un único argumento de estado. Se corrigió esa llamada antes de acceder al banco.

Tras las respuestas HTTP 503 en cuatro clases de GPU, la versión v2m quedó fijada como serie primaria en la revisión `54bf0acf68c085a6599fd9d983d4bd143ae6a442`. Superó el control técnico con diez consultas completas, las mismas con prefijo de 376 tokens y de nuevo en orden inverso. La calibración está en curso. El [segundo recuento](scripts/check_object_measurements.py) valida las posiciones esperadas a partir de la intervención sin consultar la máscara del generador ni la función de puntuación.

Se prepararon las formas y los escenarios del [segundo banco](docs/puerta-1-lector-por-objeto.md) antes de ver los resultados del primero. Los controles de redacción utilizan objetos de prueba ajenos a ambos. El [ejecutor de transferencia](src/eval/transfer_runner.py) exige la regresión publicada y favorable y verifica el código congelado. Los 600 textos de partida todavía no se han generado ni puntuado.

[ADR-017](docs/decisions/ADR-017-inventario-pares-contexto.md) fija el recuento de preguntas públicas con dos alternativas en español, con un único autor de pregunta por raíz seleccionada y sin textos idénticos entre ternas. Es un inventario de disponibilidad. El contraste de contextos permanece condicionado a la validez de la medición.

En [EXP-P39](docs/fuentes-y-tamano-efectivo.md) hay 1.699 ternas públicas con autores de preguntas y textos distintos, pero un mismo autor de respuesta interviene en 190. [ADR-018](docs/decisions/ADR-018-contexto-sin-autores-repetidos.md) fija la maximización de ternas con cuentas disjuntas en los tres papeles antes de ejecutar el inventario.

El [selector de ternas](scripts/select_disjoint_histories.py) comprueba por separado la factibilidad de cada selección y su cota. Se contrastó con enumeración exhaustiva en un conjunto artificial. Aplicar una sola vez por condición de ADR-018 y verificar después por recuento desde los índices locales.

[EXP-P40](docs/fuentes-y-tamano-efectivo.md) obtuvo un máximo de 597 raíces con dos respuestas sin autores ni textos repetidos en ningún papel. Otra selección que exige que alguna respuesta tenga seguimiento en origen llega a 267. Comparten 150 raíces. Ambas se verificaron desde los índices reservados. Las 597 familias son un recurso de desarrollo. No acreditan por sí solas el margen de contexto. No se generaron historiales nuevos.

## 7. Próxima acción

El investigador autorizó seguir con el evaluador y probar las hipótesis en muestras más grandes cuando funcione. Terminar la serie local y cotejar ambos recuentos de [ADR-015](docs/decisions/ADR-015-lectura-por-objeto.md) con una consulta por ficha sobre los 300 casos de desarrollo. Requerir la máscara y el estado completo. Solo si supera todos los mínimos medir la transferencia en 600 situaciones nuevas antes de comparar candidatos. Sigue bloqueada la comparación original con el lector de EXP-P33. Aplicar [ADR-003](docs/decisions/ADR-003-potencia-y-confirmacion.md) para dimensionar antes de una confirmación. Conservar grupos privados por conversación y separar desarrollo de confirmación. El tamaño final depende de las discordancias reales entre métodos con un criterio validado. No usar la concordancia del piloto para estimarlas. Puerta 2 sigue bloqueada.
