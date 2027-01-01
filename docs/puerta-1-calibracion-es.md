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

### Revisión humana

El [formulario sin conexión](revision-ciega-es.html) contiene 30 pares preseleccionados. No hay valoraciones humanas disponibles para esta publicación. El lector dejó ocho pares de esa selección sin resolver. Conforme al diseño, su κ con el revisor no puede acreditarse con una tabla incompleta. Se prohíbe descartar esos ocho casos para mejorar la concordancia. La clave construida y las valoraciones humanas se conservan como fuentes separadas.

## Reproducibilidad

El [banco de desarrollo](../src/eval/spanish_bank.py) se fijó en `dca2217`. La revisión `0b6129b` contiene el [lector](../src/eval/relations.py), el [ejecutor](../src/eval/spanish_calibration.py) y el estado del plan previo a las inferencias. El lector utilizó bf16, modelos locales previamente fijados, lotes de diez, decodificación voraz con prefijo de array y un tope de 96 tokens. Los totales y la decisión se vuelven a calcular con [un verificador independiente](../scripts/verify_spanish_calibration.py).

```sh
python3 -m src.eval.spanish_bank
python3 -m src.eval.spanish_review --check
python3 -m scripts.verify_spanish_calibration reader registry/gate1_es_reader.json
```

La reproducción de inferencias requiere el entorno de GPU del piloto con las revisiones fijadas, Python 3.12 y una ruta de salida nueva en un directorio privado. El archivo separado de respuestas a los 30 pares nunca se publica.

```sh
python3 -m src.eval.spanish_calibration --instrument reader --out "$OUT"
```
