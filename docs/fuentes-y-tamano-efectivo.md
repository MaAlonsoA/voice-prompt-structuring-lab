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
~~~
