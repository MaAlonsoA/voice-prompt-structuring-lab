# Cuántos casos útiles aportan los bancos públicos

**Revisión en vivo del 1 de enero de 2027** · [Recuentos completos](../registry/public_bank_counts.json) · [Plan de potencia](decisions/ADR-003-potencia-y-confirmacion.md)

El banco que falta es el de **dictados largos en español con varias instrucciones, referencias al historial y cambios de decisión verificables**. En las fuentes auditadas hay material para medir cada fenómeno por separado. Sumar todas sus filas daría una cifra sin interpretación estadística.

## Una fuente por pregunta

| Fuente | Recuento comprobado | Uso posible | Límite |
|---|---|---|---|
| [Voice Arena](https://huggingface.co/datasets/VoiceArena/Dictation_Dataset/tree/ab671bb28d33defac2955fda2a588e75599a368b) | 151 clips en inglés, 147 textos hablados distintos y 71 hablantes | Comparar lo que se dijo con la versión que se pretendía escribir. 121 pares difieren | Los 48 casos de prompts para IA o código proceden de 39 hablantes y ninguno alcanza 80 palabras |
| [Audio MultiChallenge](https://huggingface.co/datasets/ScaleAI/audiomc/tree/90ea11040fd05f41cf433b90f97ada45d847c500) | 452 identificadores. 117 de edición durante el habla, 120 de retención de instrucciones, 132 de memoria inferencial y 83 de coherencia | Separar cambio de intención y recuerdo del historial | [El estudio](https://aclanthology.org/2026.acl-long.1654/) trabaja con 47 hablantes. Las 1.712 rúbricas se agrupan por conversación |
| [Multi-IF](https://huggingface.co/datasets/facebook/Multi-IF/tree/0ab97ce0b45c7f57772e8ba2ac1616f4b00bd3aa) | 4.501 filas en ocho idiomas. 516 españolas asociadas a 287 claves de IFEval. 269 claves ajenas al piloto | Restricciones en seguimientos escritos con versiones equivalentes en inglés | Solo dos primeros turnos españoles llegan a 80 palabras. Ninguno de los 1.032 turnos posteriores llega a esa longitud |
| [DOWIS](https://huggingface.co/datasets/maikezu/dowis/tree/b267bb14b1fbf6db7e0cc6fb3ac96c74205b3e18) | 1.320 filas en 12 idiomas y 11 tareas. 110 en español, 109 textos distintos, cinco estilos, máximo de 56 palabras | Comprobar si la redacción cambia la interpretación de una misma tarea | Diez versiones por tarea e idioma. Es lectura de consignas. El [artículo original](https://www.isca-archive.org/interspeech_2026/zufle26_interspeech.html) describe una versión anterior con nueve tareas y once idiomas |
| [RECAP](https://huggingface.co/datasets/megagonlabs/recap/tree/0a4bbdeb13e68b0bd2d38bbebdef8165e7ba3954) | 750 diálogos completos distintos, cinco dominios, 150 por tipo de intención y 250 por grupo de longitud | Separar cambio de objetivo, ruido, petición incompleta, intención múltiple y control | El archivo contiene conversaciones y categorías. Para medir fielmente una reescritura se requieren referencias adicionales. [El trabajo](https://arxiv.org/abs/2509.04472) evalúa utilidad para planificar |
| [Kanso Dictation Bench v1](https://huggingface.co/datasets/BuilderHelm/Kanso-Dictation-Bench-v1/tree/f9aff97553f0db5152a8c2f4b3a07ac6c8f02bd1) | 300 controles con entrada y referencia idénticas, otras 1.200 entradas de formato | Control negativo de sobreborrado, cifras y reinicios | Texto sintético en inglés. Máximo de 34 palabras en preservación y 48 en formato. Las dos pistas llevan denominadores distintos |
| [OpenAssistant 2](https://huggingface.co/datasets/OpenAssistant/oasst2/tree/179dd21fc55192153d94adb0e0ce8f69e222bf75) | 4.858 seguimientos con historial completo en español, 1.357 árboles, 181 árboles con algún seguimiento de al menos 80 palabras | Ensayar referencias a turnos anteriores con lenguaje escrito | Ramas colaborativas, sin intención formal verificada ni voz |
| [AudioAgentBench](https://arxiv.org/abs/2612.04598v1) | 221 turnos en seis guiones. 82 turnos con llamada requerida. Máximo de 55 palabras por turno | Observar el efecto acumulado de correcciones y ambigüedades con estado conocido | Los guiones son en inglés y los turnos de una misma tarea están vinculados |

## Cuánto historial escrito en español se puede recuperar

En [OpenAssistant 2](https://huggingface.co/datasets/OpenAssistant/oasst2/blob/179dd21fc55192153d94adb0e0ce8f69e222bf75/README.md) hay 28.199 mensajes etiquetados en español, de los que 9.260 corresponden al papel de usuario. Para contar un seguimiento exigimos que exista la cadena completa hasta la raíz, que cada turno tenga texto, etiqueta de español, revisión positiva y marcas de borrado y generación sintética explícitamente desactivadas. El mensaje debe tener al menos una pareja anterior de pregunta y respuesta. Un mensaje posterior válido no rescata una cadena anterior incompleta.

| Filtro | Mensajes de usuario | Árboles | Raíces textuales distintas | Identificadores de contribuyente en el turno |
|---|---:|---:|---:|---:|
| Pregunta inicial válida | 4.250 | 4.250 | 4.230 | 2.442 |
| Seguimiento válido | 4.858 | 1.357 | 1.354 | 1.393 |
| Seguimiento con respuesta posterior admisible | 2.749 | 1.349 | 1.346 | 1.004 |
| Seguimiento de al menos 80 palabras | 212 | 181 | 181 | 136 |
| Seguimiento largo y respuesta posterior admisible | 116 | 109 | 109 | 77 |
| Mismo identificador en todos los turnos de usuario de la rama | 16 | 13 | 13 | 3 |
| Mismo identificador y seguimiento largo | 0 | 0 | 0 | 0 |

Las filas son subconjuntos que se solapan. Las raíces textuales se comparan tras normalizar Unicode, espacios y mayúsculas. Las 1.357 raíces con seguimientos incluyen alternativas de una misma conversación. Para una prueba de contexto se puede elegir una rama por raíz, separar raíces repetidas entre particiones y controlar la dependencia entre contribuyentes. Un identificador publicado no acredita una persona única.

La [metodología de OpenAssistant](https://arxiv.org/abs/2304.07327) permite continuar la conversación en el papel de usuario. Conservar la cadena significa recuperar lo que dice el historial. No demuestra que la persona que inició la tarea la continuara, ni que una respuesta publicada determine la intención correcta. El banco sirve para explorar referencias contextuales. Los dictados personales largos siguen requiriendo una muestra aparte.

**Control del recuento.** Los identificadores de árbol de los 135.174 nodos anidados venían vacíos. El control previo detuvo la lectura en la primera raíz. Se comprobó que la clave del contenedor coincide con la del mensaje inicial en los 13.854 árboles y que todas las referencias al padre son correctas. El recuento descendente se reprodujo desde el archivo plano, ascendiendo desde cada mensaje con su identificador de árbol. Coincidieron los recuentos de mensajes y árboles de los once estratos. [Resultados agregados](../registry/public_spanish_histories.json) · [Código y huellas de ambas distribuciones](../scripts/count_spanish_histories.py). Revisión en vivo del 1 de enero de 2027, sin inferencias sobre estos documentos.

## Cuando 221 turnos proceden de solo seis guiones

El [repositorio de AudioAgentBench](https://github.com/Design-Arena/audio-agent-bench) describe sesiones con turnos sucesivos. Al comprobar los archivos de [conferencia](https://huggingface.co/datasets/arcada-labs/conversation-bench), [citas](https://huggingface.co/datasets/arcada-labs/appointment-bench), [asistente](https://huggingface.co/datasets/arcada-labs/assistant-bench), [evento](https://huggingface.co/datasets/arcada-labs/event-bench), [compra](https://huggingface.co/datasets/arcada-labs/grocery-bench) y [producto](https://huggingface.co/datasets/arcada-labs/product-bench) se recuperaron 75, 25, 31, 29, 30 y 31 turnos. Los documentos registran 11 turnos con etiqueta de corrección implícita y 28 con entidad ambigua. Las etiquetas pueden coincidir. En 82 turnos se exige una o más llamadas a herramientas. Ninguno alcanza las 80 palabras en el texto de entrada.

Esta fuente ofrece ejemplos de cómo comprobar si una corrección sobrevive en el estado de una tarea. No hay 221 conversaciones independientes y las variantes de audio de un mismo guion tampoco resuelven ese problema. [Resultados agregados](../registry/public_audio_traces.json) · [Revisiones y huellas fijadas](../scripts/count_audio_traces.py). Consulta y comprobación del 1 de enero de 2027, sin invocación de herramientas del banco.

## De 516 filas españolas a 269 tareas candidatas

1. El [artículo de Multi-IF](https://arxiv.org/abs/2410.15553) describe la derivación de tareas de [IFEval](https://huggingface.co/datasets/google/IFEval/tree/966cd89545d6b6acfd7638bc708b98261ca58e84). El CSV tiene una clave por fila, incluida la variante y el idioma. El primer componente coincide con una clave de IFEval en todas las filas. Los identificadores de restricciones del primer turno coinciden con los originales en las 909 entradas inglesas y las 516 españolas. En inglés el texto inicial coincide exactamente en 905 de 909 casos. Se agrupa de forma conservadora por ese origen.
2. En español hay 514 tríos de mensajes diferentes y 422 textos iniciales únicos. Las 516 versiones tienen una pareja en inglés y 229 claves de origen aparecen dos veces en español. Cambiar de idioma o variar una restricción posterior conserva la dependencia con la tarea base.
3. En el nodo del piloto se cruzaron por coincidencia exacta las 20 instrucciones con rectificación inyectada y las 15 de control con la revisión de IFEval. Se resolvieron las 35. **18 claves del piloto reaparecen en 32 filas españolas.** Tras excluirlas quedan 484 filas para 269 claves. Ninguna de estas cifras certifica independencia temática o ausencia de exposición durante el entrenamiento.
4. Si el propósito es estimar transferencia a casos nuevos, todas las variantes de una misma clave deben viajar juntas a desarrollo o confirmación. Si el propósito es aislar el efecto del idioma, emparejar versiones según la misma clave y variante. El análisis sigue agrupado por tarea de origen.

La auditoría contabilizó también 56 filas sin tercer turno en el conjunto multilingüe. La cifra no afecta a los tríos españoles. La longitud se calcula sobre el contenido del mensaje, separando por espacios, sin contar las claves del JSON.

## Qué prueba merece el siguiente presupuesto de anotación

- **Contraejemplos.** Las referencias dobles de Voice Arena y los retos de edición de Audio MultiChallenge permiten diseñar controles donde se sabe si una cláusula debe conservarse o retirarse. Conviene distinguir errores de transcripción, reformulación y vigencia. El [marcador de edición de Voice Arena](https://voicearena.com/dictation-bench) estima caracteres a corregir con apoyo de un juez. Una inversión de permiso puede costar muy pocos caracteres y ser el fallo más grave.
- **Controles negativos.** Kanso permite comprobar si el sistema daña prosa breve y limpia. Aunque hubiese cero incidentes entre 300 casos, la interpretación poblacional exige justificar independencia y representatividad. DOWIS permite cruzar el estilo con la tarea en español, sin simular que cada estilo es un encargo nuevo.
- **Uso personal.** El piloto contiene 21 dictados de al menos 80 palabras, 20 de ellos privados. Para hablar de este uso, reservar conversaciones reales nuevas, muestrear por sesión y distinguir las grabaciones espontáneas de las leídas. Anotar por separado la decisión vigente y cualquier cambio de permiso. Cuando no exista evidencia del referente, registrar incertidumbre.

La ficha de Voice Arena y el archivo en la revisión fijada contienen 151 ejemplos. La [página del benchmark](https://voicearena.com/dictation-bench) describe 150. Se emplea el recuento del archivo. En la ficha se mencionan 27 autocorrecciones. El fichero no incluye una columna que permita localizarlas por fila. No se asigna esa etiqueta con una búsqueda de palabras. Las diez entradas de 80 palabras o más pertenecen al dominio de textos largos.

## Acceso, revisión y reproducción

Las consultas anteriores se hicieron sobre fuentes públicas y solo produjeron inventarios. No se usaron como nuevos casos para seleccionar candidatos, calibrar el verificador o abrir una muestra de confirmación.

- [Inventario de conversaciones](../scripts/count_public_banks.py) comprueba huellas, lee únicamente las columnas de identificador y eje en Audio MultiChallenge y cuenta las familias de Multi-IF. El parámetro opcional de caché permite auditar el solapamiento en el entorno que custodia el piloto.
- [Inventario de dictado](../scripts/count_dictation_controls.py) usa bloques de Parquet y no decodifica audio. Las columnas de texto se procesan de forma transitoria para los recuentos.
- No se redistribuyen archivos de los conjuntos. Revisar las licencias y las condiciones de cada enlace antes del uso. RECAP incluye términos específicos para componentes de terceros. Las fichas de [BASIS](https://huggingface.co/datasets/basis-ai/basis-conversations-1500) y [Luel](https://huggingface.co/datasets/Luel-ai/luel-conversational-speech-samples) exigen acceso autorizado. Estas dos últimas fuentes no se cuentan como material disponible.

Con Python 3.12 y PyArrow, desde la raíz del proyecto y con conexión a las fuentes públicas, se pueden reproducir los recuentos sin ejecutar modelos.

~~~sh
python3 -m scripts.count_public_banks --audio
python3 -m scripts.count_dictation_controls --dowis
python3 -m scripts.count_spanish_histories
python3 -m scripts.count_audio_traces
~~~

## Dos alternativas que comparten pregunta

El [inventario de ADR-017](decisions/ADR-017-inventario-pares-contexto.md), ejecutado el 1 de enero de 2027 sobre el mismo archivo verificado, cuenta conversaciones posibles para un experimento de referencias. Cada terna contiene una pregunta y dos respuestas de colaboradores diferentes. Se podría añadir una decisión opuesta en dos copias del mismo historial y repetir un último mensaje ambiguo. En ese diseño la decisión y el último turno son construidos. Se contaría una familia por pregunta.

| EXP-P39 · Selección acumulativa | Raíces | Autores de pregunta | Preguntas de 80 palabras o más | Con seguimiento en alguna alternativa |
|---|---:|---:|---:|---:|
| Dos textos de respuesta distintos | 4.249 | 2.442 | 74 | 1.357 |
| Límites de extensión y contenido | 2.576 | 1.702 | 28 | 729 |
| Una pregunta por autor y textos sin repetir | 1.699 | 1.699 | 20 | 451 |

En las dos primeras filas se admiten todas las alternativas elegibles y en la tercera se retienen solo dos por raíz. [Los recuentos](../registry/public_context_pairs.json) se reproducen con `python3 -m scripts.count_context_pairs`. Las 1.699 ternas tienen 5.097 textos normalizados distintos. De los 1.288 autores de respuestas, 478 participan en más de una terna, 462 aparecen además como autores de pregunta y el más frecuente interviene en 190 ternas. Solo se identifican cuentas dentro del corpus. Los identificadores no acreditan identidad física.

El inventario indica disponibilidad. No mide la capacidad de resolver referencias de un agente ni amplía los 60 seguimientos del piloto. Un texto largo añadido en una prueba de contexto no convierte en dictado largo la pregunta original.

### Una sola intervención por cuenta en toda la selección

En [EXP-P40](decisions/ADR-018-contexto-sin-autores-repetidos.md) se volvieron a considerar las 2.576 preguntas que cumplían los límites de extensión y contenido, con todas sus respuestas admisibles. Se exigió que ninguna cuenta figurase más de una vez entre **todos** los autores de las preguntas y respuestas elegidas. También se prohibieron los textos normalizados repetidos. En cada universo el valor alcanzado coincide con la cota superior del optimizador.

| Selección | Máximo de ternas | Cuentas distintas | Textos distintos | Preguntas largas | Respuestas largas | Con seguimiento previo |
|---|---:|---:|---:|---:|---:|---:|
| A · Dos respuestas | 597 | 1.791 | 1.791 | 6 | 398 | 178 |
| B · Alguna respuesta con seguimiento | 267 | 801 | 801 | 2 | 179 | 267 |

Las soluciones elegidas comparten 150 raíces, 127 de ellas con las mismas dos respuestas. Estos solapamientos son un recuento descriptivo posterior a la selección. Los máximos se refieren a los filtros y al archivo concretos. Los desgloses pueden cambiar entre selecciones óptimas. Las cuentas diferentes no garantizan independencia estadística. Los seguimientos previos solo sirven de filtro en B y no entran como cuarto mensaje ni como una observación adicional.

El conjunto A permite ensayar más contextos que los 60 seguimientos del piloto. Incluso si en 597 preguntas se obtuvieran cero fallos, bajo independencia y detección perfecta el límite unilateral binomial del 95 % sería 0,501 %. Esta cuenta no acredita no inferioridad pareada. Con una discordancia hipotética del 5 % y el margen de un punto, [la planificación de ADR-003](decisions/ADR-003-potencia-y-confirmacion.md) da 5.364 pares independientes. Es una advertencia sobre la precisión alcanzable, sin afirmar que vaya a producirse ese nivel de discordancia.

[Resultado agregado y huellas conjuntas](../registry/public_disjoint_histories.json) · [Código de selección y recuento](../scripts/select_disjoint_histories.py). Para reproducir con las versiones de ADR-018, usar un prefijo de estado nuevo en el directorio ignorado. La verificación vuelve a leer los enlaces, autores, textos e índices de las selecciones, sin ejecutar de nuevo el optimizador.

```sh
python3 -m scripts.select_disjoint_histories --state "$STATE"
python3 -m scripts.select_disjoint_histories --state "$STATE" --verify
```
