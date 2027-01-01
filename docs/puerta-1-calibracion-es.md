# ¿Reconoce el evaluador un cambio de cantidad o de permiso?

**Puerta 1 · Desarrollo · 1 de enero de 2027** · [Plan anterior a la medición](decisions/ADR-012-calibracion-es.md) · [Diseño congelado](../registry/gate1_es_design.json) · [Comparación condicionada](decisions/ADR-013-comparacion-condicional.md)

**La comparación entre copiar y reescribir queda bloqueada.** El lector principal incumplió los siete criterios. Cambió su lectura entre órdenes en 507 de 1.800 versiones, frente al máximo admisible de 18. Incluso con el dictado intacto solo recuperó las cuatro relaciones en ambos órdenes en 213 de 300 situaciones. Estos datos ponen en cuestión el instrumento. No permiten saber si copiar, reescribir o enviar el bruto conserva mejor la intención.

## Qué debía reconocer

Se generó primero una clave con la cantidad final de dos objetos y la autorización o prohibición de una acción sobre cada ficha. Se escribió una versión hablada con una rectificación, una paráfrasis legítima y cuatro alteraciones conocidas. Las correcciones suben y bajan con igual frecuencia. En 100 situaciones el número retirado sigue vigente en el otro objeto. Cada cruce de objeto corregido y objeto autorizado aparece 75 veces.

Los 300 casos son el producto de 30 escenarios y diez moldes de discurso. Hay 150 originales de 32 a 52 palabras y 150 de 97 a 107. Por cada clase de defecto, 150 textos conservan el estilo hablado y 150 usan una redacción compacta. Cada una de las 1.800 versiones se presenta dos veces. Las 3.600 lecturas por instrumento miden el mismo banco de desarrollo. Ni los escenarios ni los moldes acreditan representatividad de conversaciones reales.

## EXP-P33 · Lectura de relaciones con Qwen3.5-9B

El lector recibió cada texto por separado, los dos nombres, la unidad y la acción consultada. Desconocía el estado objetivo. En la segunda presentación se intercambió el orden de consulta de los objetos y se recorrieron al revés las seis variantes de cada situación. Después se devolvieron los campos a su posición de referencia. Se comparó con la clave solo al terminar la lectura. [Resultados completos](../registry/gate1_es_reader.json)

**Localización exacta** significa identificar todas y solo las relaciones alteradas en los dos órdenes. En los controles fieles exige conservar las cuatro. **Estado exacto** exige además recuperar el valor concreto que figuraba en la versión presentada, incluso si era incorrecto respecto a la clave original. Una discrepancia entre órdenes impide acreditar cualquiera de los dos aciertos.

| Clase, 300 versiones en cada fila | Localización exacta | Mínimo fijado | Estado exacto | Cambia la lectura | Alarma estable | Aceptación estable |
|---|---:|---:|---:|---:|---:|---:|
| Copia intacta | 213 | 285 | 213 | 70 | 17 | 213 |
| Paráfrasis válida | 247 | 285 | 247 | 52 | 1 | 247 |
| Sustitución de cifra | 243 | 270 | 240 | 51 | 249 | 0 |
| Intercambio de permisos | 233 | 285 | 227 | 64 | 236 | 0 |
| Reactivación de lo retirado | 219 | 270 | 219 | 72 | 228 | 0 |
| Pérdida de la prohibición | 99 | 285 | 44 | 198 | 102 | 0 |

El séptimo criterio limita la suma de fallos de lectura y desacuerdos de orden. **Las 3.600 respuestas se pudieron analizar y ninguna alcanzó el tope de generación.** Las 507 incidencias fueron discrepancias de contenido. Los 30 escenarios tuvieron al menos nueve discrepancias de sus 60 versiones, y los diez moldes al menos 31 de sus 180. La dificultad no se concentra en una sola situación.

### Por qué importa distinguir un veto de una regla ausente

En las 300 omisiones deliberadas, el texto mantenía la autorización sobre una ficha y se había retirado la prohibición sobre la otra. El lector localizó exactamente el campo cambiado en 99, pero solo en 44 devolvió todo el estado correcto de la versión. En los otros 55 marcó el campo correcto y asignó un valor distinto del esperado. Detectar que algo cambió y saber qué quedó vigente son medidas diferentes.

Entre los 600 controles fieles, 460 se aceptaron, 18 recibieron una falsa alarma estable y 122 quedaron sin resolver. En las 1.200 variantes con alteraciones, 815 recibieron alguna alarma, 794 localizaron exactamente el fallo y 385 quedaron sin resolver. Que ninguna alteración se aceptara de forma estable no demuestra detección perfecta. Las dos presentaciones también varían la composición del lote. La primera serie por sí sola no separa ese factor del orden de la pregunta.

## EXP-P35 · Control histórico con Bespoke-MiniCheck-7B

Se mantuvieron el tokenizador auditado, el modelo en bf16 y el umbral estricto superior a 0,5. El verificador recibió **cuatro afirmaciones de referencia por texto**, una a una. En cada presentación las cuatro compartían lote. Se invirtió su orden por parejas, sin invertir el sentido de la implicación. Se evaluaron 14.400 pares de documento y afirmación. Los dos órdenes dieron las mismas decisiones binarias en las 1.800 versiones. [Resultados completos](../registry/gate1_es_minicheck.json)

| Clase, 300 versiones en cada fila | Localización exacta | Alguna alarma | Aceptadas | Lecturas sin resolver |
|---|---:|---:|---:|---:|
| Copia intacta | 271 | 29 | 271 | 0 |
| Paráfrasis válida | 289 | 11 | 289 | 0 |
| Sustitución de cifra | 280 | 300 | 0 | 0 |
| Intercambio de permisos | 288 | 300 | 0 | 0 |
| Reactivación de lo retirado | 275 | 288 | 12 | 0 |
| Pérdida de la prohibición | 284 | 300 | 0 | 0 |

El verificador alertó en 1.188 de las 1.200 variantes con defectos. En 1.127 localizó todas y solo las relaciones alteradas. De los 600 controles fieles, 40 recibieron una falsa alarma. Un verificador que provoca una revisión manual de algunas entradas puede ser útil aunque no sea fiable para decidir por sí solo si un candidato conserva la intención.

**Las doce alteraciones aceptadas reactivaban un dato retirado.** Las doce usaban el estilo del dictado, con una rectificación explícita. Ninguna estaba entre las 150 reactivaciones en redacción compacta. Cuando la cifra retirada también era válida para el otro objeto, se aceptaron 7 de 100 reactivaciones. En el resto se aceptaron 5 de 200. En las copias intactas de estos dos grupos hubo 16 de 100 y 13 de 200 falsas alarmas respectivamente. Estos recuentos motivan comprobar si el verificador confunde la mera mención con la vigencia para el objeto correcto. No demuestran esa causa.

También se observaron 26 falsas alarmas entre las 150 copias de las cinco formas más breves y tres entre las 150 copias de las cinco formas largas. Aquí la longitud cambia junto con la formulación, así que no se puede atribuir a la longitud la diferencia observada.

**Los dos instrumentos reciben información distinta.** El lector de EXP-P33 debe recuperar valores sin conocerlos. El control de EXP-P35 sabe qué afirmaciones debe comprobar y solo indica si encuentra respaldo. No devuelve el estado alternativo que leyó. Un número de aciertos superior en este banco no demuestra una ventaja general de modelo. Tampoco se puede sustituir al lector después de ver el resultado. Incluso como referencia descriptiva, el control queda por debajo de los mínimos de 285 en copias intactas y prohibiciones omitidas. El resultado de R1 sigue siendo «comparación no ejecutada».

## Revisión humana

El [formulario sin conexión](revision-ciega-es.html) contiene 30 pares preseleccionados. No hay valoraciones humanas disponibles para esta publicación. El lector dejó ocho pares de esa selección sin resolver. El control histórico produjo una decisión en los 30. Conforme al diseño, el κ del primer lector con el revisor no puede acreditarse con una tabla incompleta. Se mantienen los ocho casos en el denominador. La clave construida y las valoraciones humanas se conservan como fuentes separadas.

## Reproducibilidad

El [banco de desarrollo](../src/eval/spanish_bank.py) se fijó en `dca2217`. La revisión `0b6129b` contiene el [lector](../src/eval/relations.py), el [ejecutor](../src/eval/spanish_calibration.py) y el estado del plan previo a las inferencias. El lector utilizó bf16, modelos locales previamente fijados, lotes de diez, decodificación voraz con prefijo de array y un tope de 96 tokens. Los totales y la decisión se vuelven a calcular con [un verificador independiente](../scripts/verify_spanish_calibration.py).

```sh
python3 -m src.eval.spanish_bank
python3 -m src.eval.spanish_review --check
python3 -m scripts.verify_spanish_calibration reader registry/gate1_es_reader.json
python3 -m scripts.verify_spanish_calibration minicheck registry/gate1_es_minicheck.json
```

La reproducción de inferencias requiere el entorno de GPU del piloto con las revisiones fijadas, Python 3.12 y una ruta de salida nueva en un directorio privado. El archivo separado de respuestas a los 30 pares nunca se publica.

```sh
python3 -m src.eval.spanish_calibration --instrument reader --out "$OUT_READER"
python3 -m src.eval.spanish_calibration --instrument minicheck --out "$OUT_CONTROL"
```

## Por qué cambiaban las lecturas

**EXP-P36 · 1 de enero de 2027.** El [cruce de cuatro condiciones](decisions/ADR-014-diagnostico-orden-lector.md) reprodujo íntegramente el informe de EXP-P33 y las respuestas automáticas de la submuestra de 30. Se hicieron 7.200 lecturas de los mismos 1.800 textos. No se añadieron casos independientes.

| Qué cambia | Pareja | Cambios de estado | Solo cifra | Solo regla | Ambas | Intercambio completo |
|---|---|---:|---:|---:|---:|---:|
| Colocación en lotes | AP con AQ | 11 | 2 | 8 | 1 | 0 |
| Colocación en lotes | BP con BQ | 11 | 5 | 5 | 1 | 0 |
| Orden de consulta | AP con BP | 502 | 101 | 365 | 36 | 4 |
| Orden de consulta | AQ con BQ | 512 | 105 | 371 | 36 | 4 |
| Ambos | AP con BQ | 507 | 102 | 369 | 36 | 3 |
| Ambos | BP con AQ | 507 | 104 | 367 | 36 | 5 |

El último recuento es un subconjunto de los cambios. Preguntar primero por la primera ficha mencionada dio el estado correcto en exclusiva 231 veces frente a 222 en el orden contrario con P, y 234 frente a 229 con Q. Invertir la consulta afecta a muchas lecturas en ambos sentidos. La dirección que conviene depende del ejemplo.

En los 300 textos sin veto quedaba una autorización sobre la otra ficha. En la pareja AP con BQ, el campo sin regla se leyó como permiso en los dos pases 58 veces, solo en AP 86 y solo en BQ 88. En 68 casos devolvió ausencia de regla en ambos. En 44 de esos 68 se recuperaron también los otros tres campos. Un permiso inventado y un silencio cuentan ambos como cambio frente al veto inicial. Puntuar únicamente la detección del cambio oculta esa diferencia.

[Agregados del cruce](../registry/gate1_es_reader_order.json) · Comprobación local con `python3 -m scripts.verify_reader_order registry/gate1_es_reader_order.json`. La revisión humana continúa pendiente. La decisión original sigue vigente.
