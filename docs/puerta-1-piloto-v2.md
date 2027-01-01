# Puerta 1 · Qué mide el piloto v2

**1 de enero de 2027** · [Protocolo aprobado](fase-0-protocolo-laboratorio.md) · [Código del piloto](../src/eval/gate1_runner.py) · [Registro](../registry/experiments_log.csv)

## Resultado del piloto

**Ninguna de las siete alternativas acredita los requisitos de Puerta 1. La utilidad de reconstruir el dictado sigue abierta.** Conservamos el bruto por defecto y dejamos Puerta 2 bloqueada. Antes de aumentar el volumen hay que corregir la medición.

- **El control de identidad detectó falsas alarmas.** Los 30 textos limpios se devolvieron intactos en la línea base. Sus 59 unidades de referencia figuran literalmente en el original. Aun así, el verificador clasificó **10 de 59** como perdidas. También marcó **142 de 391** fragmentos del propio dictado bruto como carentes de respaldo. Estas cifras miden limitaciones del procedimiento, sin que mediara reescritura.
- **El formato funcionó de manera consistente en esta muestra.** La configuración de Qwen 4 con gramática obligatoria produjo 98 estructuras válidas en 98 llamadas. La validación del esquema acredita que se pudo procesar la respuesta. Queda por comprobar qué ideas conservó.
- **La coincidencia global oculta diferencias entre casos.** Con Qwen 4 y con el bruto hubo 6 concordancias de 60 con la referencia indirecta. Cuatro fueron comunes, dos exclusivas de cada condición. Solo cambiaron 18 entradas y la independencia de los historiales privados sigue sin verificar. Los datos no permiten afirmar equivalencia ni superioridad.

## Diseño ejecutado

Se procesaron 150 dictados con las mismas entradas para cada configuración. Hay 40 casos de dictado en inglés, 30 preguntas con disfluencias, 20 instrucciones con rectificación inyectada y 60 dictados privados. Los 30 controles limpios y los 60 turnos con historial se analizan por separado. La prueba de repetibilidad reutiliza 30 entradas del banco principal.

Solo **21 de 150** dictados alcanzaron 80 palabras, 20 privados y uno público. Las 60 entradas privadas activaban algún marcador léxico de posible rectificación, pero solo cuatro recibieron unidades retiradas en la referencia automática, ocho unidades en total. Un marcador lingüístico puede introducir una reformulación sin descartar ninguna orden. Es necesaria una revisión independiente. El ensayo de repetibilidad incluyó cuatro dictados privados de los 30.

El banco público difiere del plan inicial. Sustituye las fuentes previstas de conversación en español y voz por instrucciones con rectificación inyectada. El idioma y el origen de los datos quedan confundidos. El banco de seguimiento contiene 40 ejemplos de CANARD y 20 coincidencias recuperadas del corpus privado. Las 20 son candidatas, pendientes de validación individual. Los historiales públicos se reconstruyeron alternando roles en hasta cuatro fragmentos de texto. Esta aproximación puede cambiar los turnos originales. No intervino MultiChallenge en esta muestra.

## Qué parte del banco permite detectar cada fallo

La [auditoría de denominadores](../scripts/pilot_denominators.py) cuenta entradas con al menos una señal, una sola vez por indicador. Las columnas se solapan. Los detectores de patrones pueden ignorar formulaciones válidas o señalar menciones sin valor de instrucción.

| Banco principal | Entradas | ≥ 80 palabras | Con unidad crítica | Con unidad retirada | Con literal | Con patrón de permiso evaluado |
|---|---:|---:|---:|---:|---:|---:|
| Público | 90 | 1 | 67 | 42 | 35 | 7 |
| Privado | 60 | 20 | 43 | 4 | 8 | 0 |
| Total | 150 | 21 | 110 | 46 | 43 | 7 |

Solo **7 de 150** entradas podían activar el indicador de cambio de permiso. En los 60 dictados privados la regla no identificó ninguna oportunidad. Se desconoce cuántos permisos reales había. Incluso con siete ensayos independientes y un detector perfecto, cero fallos dejarían un límite superior unilateral del 95 % del 34,8 %. Para medir este riesgo hacen falta ejemplos revisados que contengan permisos explícitos de distinto alcance.

En el banco de contexto, cuatro de los 60 seguimientos alcanzan 80 palabras. El indicador de pérdida de referencias solo se activa ante un conjunto reducido de expresiones. Reconoció una o más en 8 de los 20 seguimientos privados y en ninguna de las 40 preguntas públicas. El resto puede contener referencias que el detector desconoce.

## Cuándo cambió el texto del seguimiento

Se recuperaron los identificadores públicos a partir de pregunta e historial. Los 40 turnos públicos pertenecían a 36 diálogos. Las 20 entradas privadas tenían 18 ventanas de historial distintas. Dos entradas privadas coinciden con dictados del banco principal. El [análisis de potencia y agrupación](decisions/ADR-003-potencia-y-confirmacion.md) explica por qué las repeticiones y los turnos de una misma conversación no multiplican el tamaño de muestra.

| Configuración | Textos modificados en CANARD / 40 | Textos privados modificados / 20 | Ventanas privadas distintas entre los modificados | Entradas idénticas con respuesta distinta al bruto / entradas idénticas |
|---|---:|---:|---:|---:|
| Reescritura libre 4B | 40 | 20 | 18 | Sin entradas idénticas |
| A3 ciego 9B | 0 | 15 | 13 | 2 / 45 |
| A3 ciego Qwen 4 | 0 | 18 | 16 | 2 / 42 |
| A3 contexto breve 9B | 0 | 13 | 12 | 2 / 47 |

La comparación de igualdad se hace sobre el texto completo. En las variantes A3 ciegas, la regla previa evitó las 40 llamadas públicas. En la variante con contexto breve el texto público final también quedó intacto. Los 40 casos miden el comportamiento de dejar pasar preguntas cortas y aportan escasa información sobre la reescritura de seguimientos complejos. Las dos variantes de 9B entregaron textos distintos entre sí en solo 13 de los 60 turnos. Las diferencias entre respuestas a entradas idénticas deben conservarse como variación del agente o de la ejecución. El texto diferente por sí solo no demuestra un cambio de acierto.

## Cómo leer las cifras

- **Formato.** De 150 dictados, 52 pasaron intactos por una regla previa. El denominador de validación es de 98 llamadas por configuración A3. Algunas estructuras aceptadas acaban en texto original por las comprobaciones posteriores. La gramática obligatoria, el motor, la precisión y el modelo cambiaron juntos en Qwen 4. La comparación solo describe las configuraciones completas.
- **Fidelidad.** El evaluador estima si una salida respalda una unidad de referencia. Los controles de texto idéntico sirven para detectar falsos positivos del evaluador. Cada tasa merece una revisión del denominador y del control antes de atribuir un error a la reescritura.
- **Contexto.** El agente destino es Qwen3.5-9B. Vio la misma ventana de historial por entrada en todas las condiciones. Se compara su respuesta con las dos primeras frases de su propia respuesta a una reformulación de referencia. Esta concordancia indirecta depende de ambas respuestas y de una reformulación generada. No acredita por sí sola la resolución correcta del referente. El contexto breve cambia también la regla de envío al extractor.
- **Repetibilidad.** Qwen3.5-9B devolvió el mismo texto final en **30 de 30** casos de A3 durante diez repeticiones. La reescritura libre con el mismo 9B coincidió en 30 de 30 con solo tres repeticiones. La variante libre del banco principal utilizó 4B. Una ruta de retorno al original también es repetible. No se repitió este ensayo con Qwen 4. El acuerdo de categorías calculado omite el orden, compara cada salida con la primera y no incluye las perturbaciones de puntuación previstas.

## Salidas y controles mecánicos

| Configuración | Estructuras válidas / 98 | Retornos por fallo | Textos sin cambio / 150 | Controles sin cambio / 30 |
| --- | ---: | ---: | ---: | ---: |
| A0 · Bruto | — | — | 150 | 30 |
| A1 · Limpieza léxica | — | — | 95 | 27 |
| A2 · Muesli v15 | — | — | 36 | 25 |
| A2 · Reescritura libre 4B | — | — | 0 | 0 |
| A3 · Qwen3.5-4B | 89 | 9 | 67 | 17 |
| A3 · Qwen3.5-9B | 66 | 33 | 90 | 16 |
| A3 · Gemma 4 E4B | 80 | 18 | 77 | 15 |
| A3 · Qwen 4 IQ4 | 98 | 0 | 59 | 14 |

Los retornos incluyen fallos de validación y de comprobación posterior. En 9B, una salida validada requirió un retorno posterior. Los textos sin cambio se cuentan comparando la salida final con la entrada exacta. Las columnas se solapan.

## Indicadores automáticos de fidelidad

Porcentajes sobre 368 unidades activas (AIR), 50 unidades retiradas (RIL) y 59 unidades de control (CODR). CCOR usa 185 unidades críticas. El número de fragmentos para HIR varía según la salida. Los intervalos son los que produjo el programa del piloto.

| Configuración | AIR ↑ | IC 95 % AIR | CCOR ↓ | PER ↓ | RIL ↓ | HIR ↓ | LIEC ↑ | CODR ↓ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A0 · Bruto | 71,74 | 66,85–76,09 | 35,68 | 0,00 | 14,00 | 36,32 | 100,00 | 16,95 |
| A1 · Limpieza léxica | 70,65 | 65,76–75,00 | 36,76 | 0,00 | 12,00 | 34,54 | 100,00 | 15,25 |
| A2 · Muesli v15 | 70,92 | 65,76–75,27 | 36,22 | 0,00 | 12,00 | 32,73 | 93,78 | 15,25 |
| A2 · Reescritura libre 4B | 49,46 | 44,02–54,08 | 49,73 | 3,33 | 2,00 | 73,56 | 93,28 | 28,81 |
| A3 · Qwen3.5-4B | 60,33 | 55,16–64,95 | 48,65 | 0,00 | 14,00 | 32,06 | 99,83 | 22,03 |
| A3 · Qwen3.5-9B | 64,13 | 58,97–68,48 | 42,70 | 0,00 | 16,00 | 33,17 | 96,83 | 23,73 |
| A3 · Gemma 4 E4B | 61,96 | 56,79–66,85 | 43,24 | 0,00 | 8,00 | 34,69 | 97,28 | 18,64 |
| A3 · Qwen 4 IQ4 | 59,24 | 54,08–63,86 | 48,11 | 0,00 | 12,00 | 29,12 | 99,83 | 13,56 |

AIR aproxima la cobertura de ideas, CCOR las omisiones críticas y PER los cambios en patrones de permiso. RIL estima qué ideas retiradas siguen vigentes, HIR el contenido sin respaldo, LIEC la conservación de literales y CODR las pérdidas en controles limpios.

Una inspección posterior de literales reprodujo las tasas mecánicas de las ocho configuraciones. En la reescritura libre faltaron 15 literales detectados en el dictado, cinco presentes también en las unidades activas de referencia. Se perdió el patrón de permiso en cinco de las siete entradas que podían activar el detector. Ambas señales requieren comprobar el alcance de la instrucción y las posibles paráfrasis. Ninguna permite atribuir automáticamente una escalada de permisos.

En las cuatro configuraciones A3, ningún literal ausente coincidió con una unidad activa según el mismo buscador permisivo. El único literal ausente con Qwen 4 tampoco figuraba en las unidades retiradas de referencia. En A3 con 9B y con Gemma, cinco de las seis ausencias por condición coincidían exclusivamente con unidades retiradas. Así se puede penalizar una rectificación correcta. Este diagnóstico exploratorio conserva las puntuaciones originales y deja pendiente la comprobación exacta de literales vigentes.

## Seguimientos con historial

| Condición | Sin cambio / 60 | Concordancia / 60 | Diferencia en pp | p de Holm | DCR (%) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bruto | 60 | 6 | — | — | 0,00 |
| Libre 4B | 0 | 3 | -5,00 | 1,0 | 11,67 |
| A3 ciego 9B | 45 | 7 | +1,67 | 1,0 | 3,33 |
| A3 ciego Qwen 4 | 42 | 6 | +0,00 | 1,0 | 1,67 |
| A3 contexto breve 9B | 47 | 6 | +0,00 | 1,0 | 0,00 |

La diferencia se obtiene de los recuentos enteros de concordancia respecto al bruto. DCR indica pérdida de referencias detectadas por patrones. Una coincidencia de texto entre dos condiciones limita la diferencia que puede atribuirse a la intervención.

### En qué pares cambió la concordancia

| Variante | Ambos | Ninguno | Solo bruto | Solo variante | Textos modificados | Solo bruto entre modificados | Solo variante entre modificados |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Libre 4B | 2 | 53 | 4 | 1 | 60 | 4 | 1 |
| A3 ciego 9B | 6 | 53 | 0 | 1 | 15 | 0 | 1 |
| A3 ciego Qwen 4 | 4 | 52 | 2 | 2 | 18 | 2 | 2 |
| A3 contexto breve 9B | 5 | 53 | 1 | 1 | 13 | 1 | 1 |

Las primeras cuatro cifras suman 60. Las dos últimas columnas describen exclusivamente los textos modificados, un subconjunto seleccionado por la propia intervención. Usarlo como muestra principal sesgaría la comparación. Los dos tipos de discordancia indican en qué dirección cambia la concordancia con una respuesta automática. Una revisión ciega debe establecer quién acertó realmente.

## Desglose de la cobertura por origen

| Configuración | Unidades públicas respaldadas / 128 | Unidades privadas respaldadas / 240 | Alarmas críticas / 185 | Retiradas con respaldo / 50 | Fragmentos sin respaldo / evaluados | Alarmas en controles / 59 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A0 · Bruto | 80 | 184 | 66 | 7 | 142 / 391 | 10 |
| A1 · Limpieza léxica | 78 | 182 | 68 | 6 | 134 / 388 | 9 |
| A2 · Muesli v15 | 79 | 182 | 67 | 6 | 127 / 388 | 9 |
| A2 · Reescritura libre 4B | 77 | 105 | 92 | 1 | 765 / 1040 | 17 |
| A3 · Qwen3.5-4B | 74 | 148 | 90 | 7 | 126 / 393 | 13 |
| A3 · Qwen3.5-9B | 75 | 161 | 79 | 8 | 132 / 398 | 14 |
| A3 · Gemma 4 E4B | 75 | 153 | 80 | 4 | 145 / 418 | 11 |
| A3 · Qwen 4 IQ4 | 77 | 141 | 89 | 6 | 122 / 419 | 8 |

Las referencias privadas reúnen 240 de las 368 unidades aunque proceden de 60 de los 150 dictados. La tasa conjunta da más peso a los dictados con más unidades. El origen, el idioma y el método de anotación varían a la vez. Ninguna diferencia entre columnas aísla el efecto del idioma.

## Límites de la decisión

De las 60 referencias privadas, 53 se pudieron interpretar automáticamente y 7 necesitaron segmentación de respaldo. Todas siguen pendientes de auditoría. El piloto aproxima las unidades con oraciones, marcas léxicas y anotaciones automáticas. Distinguir una instrucción vigente de su mera mención después de rectificar exige revisar la vigencia y el alcance de cada permiso. El comprobador de literales incluye elementos retirados, admite coincidencias parciales y normaliza mayúsculas. El detector de permisos solo busca algunas expresiones. Una tasa de cero con este detector no garantiza que el nivel de autorización se conserve.

La [ficha del evaluador](https://huggingface.co/bespokelabs/Bespoke-MiniCheck-7B) lo presenta como verificador de afirmaciones frente a documentos y etiqueta el inglés. El piloto incluye preguntas, instrucciones y español. La [implementación de referencia](https://github.com/Liyan06/MiniCheck/blob/main/minicheck/inference.py) separa las afirmaciones por oración y suma la probabilidad de «yes» entre las opciones principales. El piloto usa una normalización local entre variantes de «yes» y «no» y puede comparar dos frases juntas. Ambos recursos se consultaron el 2027-01-01. Antes de interpretar un cambio de puntuación como pérdida de intención, se necesita calibración independiente por tipo de entrada e idioma.

El programa inicial omitía la comparación estricta de fugas de ideas rectificadas frente al bruto. Se corrigió para aplicar la condición original antes de obtener las primeras puntuaciones completas. Este indicador parcial tampoco combina contexto y repetibilidad por candidato. Por eso se aplica el [protocolo completo](fase-0-protocolo-laboratorio.md#34-umbrales-gono-go-bloqueantes-de-puerta-1) para decidir. Ninguna ausencia de medición equivale a un aprobado. Los umbrales permanecen intactos.

Los intervalos automáticos de fidelidad remuestrean unidades sin agruparlas por dictado. La prueba de McNemar con corrección de Holm mide discordancias y no sustituye al intervalo pareado de no inferioridad. Con 60 turnos, un único acierto neto cambia la tasa en 1,67 puntos. Se conservan las cifras como exploratorias.

### Qué sigue sin demostrar cada hipótesis

| Hipótesis | Evidencia que falta para decidir |
|---|---|
| H1.1 · Fidelidad | Referencias independientes con vigencia, alcance de permisos y literales activos. Auditoría cruzada del verificador en español. |
| H1.2 · Contexto | Conversaciones independientes, referente correcto de cada turno y un intervalo pareado frente al margen. |
| H1.3 · Repetibilidad | Mismas repeticiones por condición, comparación de todas las parejas, orden de las cláusulas y perturbaciones de puntuación. |
| H1.4 · Texto limpio | Revisión de cada alarma con el texto original y más controles independientes para acotar un riesgo del 1 %. |

Las respuestas se puntuaron por separado con un verificador automático. Falta la revisión independiente a ciegas en ambos órdenes AB y BA. El piloto utiliza el formato de secciones en Markdown para A3. La comparación de formatos y el efecto sobre calidad, tokens, turnos y contexto acumulado corresponden a Puerta 2.

## Cómo comprobar los resultados

El [registro numérico](../registry/gate1_pilot_v2.json) recoge los denominadores y los recuentos de eventos. En AIR, el evento es una unidad identificada como respaldada. En CCOR, RIL, HIR y CODR se cuentan incidencias. Las tasas de los indicadores de permisos y literales del programa incluyen las 150 entradas, incluso cuando carecen de un patrón detectable. Las columnas de contexto miden concordancia sobre la respuesta de referencia. Los intervalos son marginales. En el [registro de experimentos](../registry/experiments_log.csv) las diferencias de tasas están en proporciones y se calculan a partir de recuentos enteros antes de redondear. Por ejemplo, 0,01 equivale a un punto porcentual.

El [extractor de agregados](../scripts/pilot_results.py) solo admite campos numéricos de una lista fija. Comprueba los denominadores, las sumas de cada tabla pareada, su compatibilidad con los totales y el ajuste de Holm. El banco privado y los resultados individuales no se publican. Se comprobó también que el ajuste numérico del cálculo de McNemar para bancos grandes conserva los resultados de las [1.891 combinaciones de discordancias posibles en 60 pares](../tests/test_mcnemar.py). En el nodo autorizado se pueden recomponer los agregados usando las salidas locales de puntuación y control.

```sh
python3 -m scripts.verify_gate1_cache "$CACHE_DIR" --public-queries > "$OUT_DIR/audit.json"
python3 -m scripts.pilot_denominators "$CACHE_DIR" > "$OUT_DIR/denominators.json"
python3 -m scripts.pilot_invariants "$CACHE_DIR" "$OUT_DIR/scores.json"
python3 -m scripts.pilot_results "$OUT_DIR/scores.json" "$OUT_DIR/audit.json" "$OUT_DIR/denominators.json"
```

## Trazabilidad

El código del piloto se conservó en `a3e3544` después del lanzamiento. Las ocho fuentes no vacías del evaluador y el estructurador coinciden byte a byte con la copia del nodo. Se verificaron Python 3.13.18, PyTorch 2.16.0, Transformers 5.27.1, Pydantic 2.14.4 y Datasets 5.2.0. Los intentos anteriores a la captura constan en `EXP-P01` a `EXP-P07`, con su base Git y las limitaciones de reproducción. El piloto v2 reutilizó las cuatro líneas base. La [comprobación de caché](../scripts/verify_gate1_cache.py) contrasta las entradas originales, los identificadores y las salidas de control en el nodo de cálculo. Los ficheros de caché contienen material privado y deben permanecer fuera de Git.

La primera puntuación se detuvo al clasificar el bruto. La [implementación del verificador](https://huggingface.co/bespokelabs/Bespoke-MiniCheck-7B/blob/main/modeling_internlm2.py) consultada el 2027-01-01 utiliza una API de caché ausente en este entorno. Se añadió `--score-only` y se desactivó la caché de generación durante la clasificación de una única pasada. Este modo comprueba las entradas y consume las salidas existentes.

El siguiente intento agotó la memoria en un lote de 16 entradas del control. Se redujo el tamaño a cuatro para todas las condiciones y se liberaron los tensores después de cada lote. El cambio puede afectar al redondeo numérico. Una comprobación independiente detectó que el cargador automático del verificador fragmentaba las etiquetas en letras. Se interrumpió la ejecución y se descartaron las puntuaciones. [ADR-004](decisions/ADR-004-tokenizacion-del-verificador.md) registra el diagnóstico y las comprobaciones aplicadas antes de usar el vocabulario original.

El control de contradicción detectó un segundo fallo de carga. El programa comprobó las frecuencias posicionales contra la configuración publicada y restauró los vectores no persistentes de las 32 capas. Tanto el control de identidad como el de contradicción superaron la comprobación previa a la puntuación con la revisión de código `6b445d1`. No se combinaron puntuaciones entre intentos.

Para ejecutar las pruebas unitarias sin cargar modelos, se puede usar este comando desde la raíz del proyecto.

```sh
uv run --no-project --python 3.12 --with 'pydantic>=2,<3' python -m unittest discover -s tests
```
