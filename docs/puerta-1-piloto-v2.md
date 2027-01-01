# Puerta 1 · Qué mide el piloto v2

**1 de enero de 2027** · [Protocolo aprobado](fase-0-protocolo-laboratorio.md) · [Código del piloto](../src/eval/gate1_runner.py) · [Registro](../registry/experiments_log.csv)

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
- **Contexto.** El agente destino es Qwen3.5-9B. Se compara su respuesta con las dos primeras frases de su propia respuesta a una reformulación de referencia. Esta concordancia indirecta depende de ambas respuestas y de una reformulación generada. No acredita por sí sola la resolución correcta del referente. El contexto breve cambia también la regla de envío al extractor.
- **Repetibilidad.** Qwen3.5-9B devolvió el mismo texto final en **30 de 30** casos de A3 durante diez repeticiones. La reescritura libre coincidió en 30 de 30 con solo tres repeticiones. Una ruta de retorno al original también es repetible. No se repitió este ensayo con Qwen 4. El acuerdo de categorías calculado omite el orden, compara cada salida con la primera y no incluye las perturbaciones de puntuación previstas.

## Límites de la decisión

De las 60 referencias privadas, 53 se pudieron interpretar automáticamente y 7 necesitaron segmentación de respaldo. Todas siguen pendientes de auditoría. El piloto aproxima las unidades con oraciones, marcas léxicas y anotaciones automáticas. Distinguir una instrucción vigente de su mera mención después de rectificar exige revisar la vigencia y el alcance de cada permiso. El comprobador de literales incluye elementos retirados, admite coincidencias parciales y normaliza mayúsculas. El detector de permisos solo busca algunas expresiones. Una tasa de cero con este detector no garantiza que el nivel de autorización se conserve.

La [ficha del evaluador](https://huggingface.co/bespokelabs/Bespoke-MiniCheck-7B) lo presenta como verificador de afirmaciones frente a documentos y etiqueta el inglés. El piloto incluye preguntas, instrucciones y español. La [implementación de referencia](https://github.com/Liyan06/MiniCheck/blob/main/minicheck/inference.py) separa las afirmaciones por oración y suma la probabilidad de «yes» entre las opciones principales. El piloto usa una normalización local entre variantes de «yes» y «no» y puede comparar dos frases juntas. Ambos recursos se consultaron el 2027-01-01. Antes de interpretar un cambio de puntuación como pérdida de intención, se necesita calibración independiente por tipo de entrada e idioma.

El programa inicial omitía la comparación estricta de fugas de ideas rectificadas frente al bruto. Se corrigió para aplicar la condición original antes de obtener las primeras puntuaciones completas. Este indicador parcial tampoco combina contexto y repetibilidad por candidato. Por eso se aplica el [protocolo completo](fase-0-protocolo-laboratorio.md#34-umbrales-gono-go-bloqueantes-de-puerta-1) para decidir. Ninguna ausencia de medición equivale a un aprobado. Los umbrales permanecen intactos.

Los intervalos automáticos de fidelidad remuestrean unidades sin agruparlas por dictado. La prueba de McNemar con corrección de Holm mide discordancias y no sustituye al intervalo pareado de no inferioridad. Con 60 turnos, un único acierto neto cambia la tasa en 1,67 puntos. Se conservan las cifras como exploratorias.

## Trazabilidad

El código del piloto se conservó en `a3e3544` después del lanzamiento. Las ocho fuentes no vacías del evaluador y el estructurador coinciden byte a byte con la copia del nodo. Se verificaron Python 3.13.18, PyTorch 2.16.0, Transformers 5.27.1, Pydantic 2.14.4 y Datasets 5.2.0. Los intentos anteriores a la captura constan en `EXP-P01` a `EXP-P07`, con su base Git y las limitaciones de reproducción. El piloto v2 reutilizó las cuatro líneas base. La [comprobación de caché](../scripts/verify_gate1_cache.py) contrasta las entradas originales, los identificadores y las salidas de control en el nodo de cálculo. Los ficheros de caché contienen material privado y deben permanecer fuera de Git.

La primera puntuación se detuvo al clasificar el bruto. La [implementación del verificador](https://huggingface.co/bespokelabs/Bespoke-MiniCheck-7B/blob/main/modeling_internlm2.py) consultada el 2027-01-01 utiliza una API de caché ausente en este entorno. Se añadió `--score-only` y se desactivó la caché de generación durante la clasificación de una única pasada. Este modo comprueba las entradas y consume las salidas existentes.

El siguiente intento agotó la memoria en un lote de 16 entradas del control. Se redujo el tamaño a cuatro para todas las condiciones y se liberaron los tensores después de cada lote. El cambio puede afectar al redondeo numérico. Una comprobación independiente detectó que el cargador automático del verificador fragmentaba las etiquetas en letras. Se interrumpió la ejecución y se descartaron las puntuaciones. [ADR-004](decisions/ADR-004-tokenizacion-del-verificador.md) registra el diagnóstico y las comprobaciones aplicadas antes de usar el vocabulario original.

Para ejecutar las pruebas unitarias sin cargar modelos, se puede usar este comando desde la raíz del proyecto.

```sh
uv run --no-project --python 3.12 --with 'pydantic>=2,<3' python -m unittest discover -s tests
```
