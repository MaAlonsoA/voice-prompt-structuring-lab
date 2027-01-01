# ADR-003 · Cuánta evidencia hace falta para confirmar el resultado

**Fecha de revisión y consulta de fuentes** · 2027-01-01

**Estado** · Propuesta v1.1 para una muestra futura, pendiente de aprobación. El [protocolo v1.0](../fase-0-protocolo-laboratorio.md) y sus umbrales se conservan. Se redactó después de iniciarse el piloto v2. La numeración del piloto identifica la implementación, no una nueva versión de los criterios científicos.

## Decisión pendiente

La muestra actual permite encontrar fallos y medir el funcionamiento del sistema. Para poder afirmar que la reconstrucción conserva la intención, propongo seleccionar una configuración de antemano y confirmarla con conversaciones nuevas, independientes y con referencias revisadas. Si la evidencia resulta insuficiente, mantener el bruto como opción operativa y la hipótesis abierta. No se ha iniciado la confirmación.

El riesgo práctico es declarar que dos métodos son equivalentes porque una prueba pequeña no encuentra diferencias. Una prueba de igualdad no resuelve la pregunta de no inferioridad. La decisión de bloquear el paso a otra fase es distinta de demostrar que el bruto es mejor.

## Qué representan los 60 casos

Los 60 son turnos de seguimiento sometidos a varias condiciones. Un acierto neto cambia la diferencia de tasas en 1,67 puntos porcentuales (pp). El margen permitido es de 1 pp para la estructuración sin historial y de 0,5 pp para la variante de contexto breve.

- **20 turnos privados.** Hay 20 dictados distintos y 18 ventanas de historial distintas por comparación exacta. Dos dictados aparecen también en el banco principal. El exportador del piloto descartó la identidad de la sesión, por lo que 18 ventanas no acreditan 18 conversaciones independientes. Las 27 coincidencias candidatas provienen de una búsqueda en 18 ficheros. Algunas pueden pertenecer a la misma conversación.
- **40 preguntas públicas.** Una pregunta no equivale necesariamente a un diálogo nuevo. Se cruzaron las 40 preguntas con su historial visible y se recuperaron **36 identificadores de diálogo**, sin asignaciones ambiguas. El piloto usó una [conversión de CANARD](https://huggingface.co/datasets/DeepPavlov/canard) cuya partición de validación tiene 2.196 consultas y 485 identificadores de diálogo al agrupar por el identificador anterior al sufijo de turno. Revisión consultada `5bb45195024c20e6dba8496ec41cd446cb89f30b`.
- **Réplicas.** Las diez ejecuciones de 30 entradas miden estabilidad en esas 30 entradas. Los modelos, variantes, jueces y frases del mismo dictado tampoco añaden conversaciones.

### Dónde intervino realmente el sistema

Las tres configuraciones A3 conservaron intactas las 40 preguntas públicas. Con Qwen 4 se modificaron 18 de los 60 turnos, todos privados, con 16 ventanas de historial distintas. Las condiciones A3 de 9B modificaron 15 sin historial y 13 con contexto breve. El [informe del piloto](../puerta-1-piloto-v2.md) conserva denominadores y limitaciones.

**La tasa de edición es distinta de la discordancia de aciertos.** Una reescritura puede conducir a la misma respuesta correcta. Además, el agente produjo algunas respuestas diferentes con una entrada idéntica. La cifra global sirve para evaluar el sistema con su regla de paso directo. Para aislar la capacidad de reconstrucción se necesita también un estrato predefinido por propiedades de la entrada, por ejemplo, seguimientos largos con referencias explícitas al historial. Se deben comparar los mismos casos aunque el sistema devuelva el original. Seleccionar solo reescrituras efectivas después de verlas puede sesgar la comparación. Ese desglose se mantiene como diagnóstico.

## Cuántos pares planificar

Cada par consiste en resolver el mismo seguimiento con el mismo historial y agente final, una vez en bruto y otra con la reconstrucción elegida. Se evalúa el referente de forma binaria con evidencia externa a las dos respuestas. Denotamos por $p_+$ la probabilidad de que solo acierte la reconstrucción y por $p_-$ la de que solo acierte el bruto. La diferencia es $D=p_+-p_-$ y la discordancia es $q=p_++p_-$. Si ambos aciertan o ambos fallan, el caso es concordante.

Como **supuestos de planificación** se toma igualdad real ($D=0$), potencia del 90 % por contraste y un límite inferior de un IC bilateral del 95 % (alfa unilateral 0,025). Se contrasta $H_0:D\leq -m$ frente a $H_1:D>-m$. El margen $m$ viene del protocolo. La tabla usa la [aproximación normal del estadístico de puntuación con estimación restringida](https://www.ncss.com/wp-content/themes/ncss/pdf/Procedures/PASS/Non-Inferiority_Tests_for_the_Difference_Between_Two_Correlated_Proportions.pdf#page=4) de [Liu y colaboradores](https://pubmed.ncbi.nlm.nih.gov/11782062/). Son escenarios de sensibilidad. La discordancia de un evaluador automático sin calibrar no se toma como la discordancia real.

| Casos donde solo uno acierta | 1 pp, 80 % | 1 pp, 90 % | 0,5 pp, 90 % | 1 pp, 90 %, cuatro contrastes |
|---:|---:|---:|---:|---:|
| 1 % | 1.105 | 1.417 | 4.710 | 1.976 |
| 2 % | 1.785 | 2.350 | 8.693 | 3.226 |
| 5 % | 4.020 | 5.364 | 21.128 | 7.305 |
| 10 % | 7.893 | 10.558 | 42.081 | 14.358 |
| 20 % | 15.715 | 21.034 | 84.079 | 28.594 |

La última columna planifica con el primer corte de Holm (0,025/4). Las demás presuponen una comparación primaria. Las filas son **pares evaluables independientes por población objetivo**. Si un mismo par sirve para cuatro métodos, no se multiplica el número de conversaciones por cuatro. La potencia simultánea de superar todos los criterios requiere una evaluación adicional. En escenarios con pocos desacuerdos esperados conviene verificar las colas discretas mediante [enumeración multinomial](https://pubmed.ncbi.nlm.nih.gov/11414572/) antes de fijar la cifra final.

Con $D=0$ se obtiene $q_0=(q+\sqrt{q^2+4(1-q)m^2})/2$ en la frontera nula. El cálculo usa

$$
n=\left\lceil
\left(\frac{z_{1-\alpha}\sqrt{q_0-m^2}+z_{1-\beta}\sqrt{q}}{m}\right)^2
\right\rceil .
$$

[El cálculo reproducible](../../scripts/plan_sample_size.py) reproduce los tres resultados de referencia del [manual estadístico, ejemplos 2 y 3](https://www.ncss.com/wp-content/themes/ncss/pdf/Procedures/PASS/Non-Inferiority_Tests_for_the_Difference_Between_Two_Correlated_Proportions.pdf#page=10) de 374, 699 y 350 pares. Si la diferencia real se acerca al margen adverso, se necesitarán más pares.

## Qué significan cero fallos

**Si se introdujera un fallo en el 1 % de los casos, un banco de 60 casos independientes tendría un 54,7 % de probabilidad de no mostrar ni uno** ($0{,}99^{60}$). Este ejemplo supone una tasa de error constante y detección perfecta de cada fallo. No estima el error del piloto.

La misma cuenta muestra el problema de la comparación pareada. Supongamos que en un 1 % de las conversaciones solo acierta el bruto y que en el otro 99 % ambos obtienen el mismo resultado. En esta situación la reconstrucción pierde justo el punto que queremos descartar. Aun así, habría un 54,7 % de probabilidad de ver **60 empates seguidos**. Es una razón concreta para exigir evidencia de no inferioridad antes de pasar de fase.

Como ilustración separada, si se observan **cero eventos** en $n$ oportunidades binarias independientes y comparables, el [límite binomial exacto unilateral del 95 %](https://www.itl.nist.gov/div898/software/dataplot/refman2/auxillar/exacbino.htm) es $1-0,05^{1/n}$. No es un intervalo para la diferencia pareada.

| Oportunidades | Riesgo compatible con cero eventos, límite superior |
|---:|---:|
| 20 | 13,91 % |
| 30 | 9,50 % |
| 60 | 4,87 % |
| 150 | 1,98 % |

Con cero eventos se necesitan al menos 149, 299 o 598 oportunidades independientes para acotar un riesgo al 2 %, 1 % o 0,5 %, respectivamente. Una muestra finita nunca certifica riesgo poblacional cero. La tolerancia observada de cero escaladas de permisos se mantiene. Un solo caso confirmado bloquea al candidato. Un dictado sin permisos no aporta una oportunidad sensible de ese tipo. No se debe aplicar esta cuenta a unidades anidadas en un mismo dictado como si fueran independientes.

## Alcance real de los bancos públicos

Contando el [archivo de la Universidad de Maryland](https://drum.lib.umd.edu/items/4fe47f0e-51f1-47aa-8436-5eeceee40412) con los [campos del proyecto original](https://qanta-org.github.io/research/projects/canard.html), se obtienen las siguientes cantidades. Se consideran seguimientos los turnos posteriores al primero. El recuento por artículo utiliza el título exacto y el de diálogo usa `QuAC_dialog_id`.

| Partición original | Preguntas | Seguimientos | Diálogos con seguimiento | Títulos distintos |
|---|---:|---:|---:|---:|
| Entrenamiento | 31.526 | 27.143 | 4.383 | 1.997 |
| Desarrollo | 3.430 | 2.940 | 490 | 442 |
| Prueba | 5.571 | 4.800 | 771 | 608 |
| Unión sin duplicar grupos | 40.527 | 34.883 | 5.644 | 2.515 |

El test original solo ofrece 771 diálogos antes de excluir solapamientos, casos ambiguos y repeticiones temáticas. Sumar entrenamiento y desarrollo al test daría una impresión engañosa de independencia. Además, las preguntas escritas en inglés caracterizan la resolución de referencias en ese dominio. Una conclusión sobre dictados reales en español necesita evidencia específica de ese uso.

## Plan de confirmación propuesto

1. **Reservar grupos completos.** Separar por conversación y, cuando corresponda, por documento o plantilla de origen. Conservar dentro del almacenamiento privado un identificador aleatorio estable por sesión. Excluir las familias del piloto del conjunto de confirmación. Cuando resulte imposible recuperar la agrupación, reservar esos casos para exploración. Seleccionar un seguimiento por grupo con semilla fija antes de ver salidas. Si se conservan varios, [tratar la dependencia por grupo](https://www.bmj.com/content/345/bmj.e5661) tanto al calcular potencia como al construir los intervalos.
2. **Validar las referencias primero.** Identificar el referente y la instrucción vigente con historial, resolver las ambigüedades con revisión independiente y ciega, registrar desacuerdos y excluir los casos irresolubles mediante reglas fijadas antes de puntuar. Separar dictados privados españoles, conversación pública y retos sintéticos. Presentar resultados por longitud, rectificación y dependencia contextual. No atribuir a los dictados personales la precisión conseguida en otro estrato.
3. **Fijar el tamaño sin observar el efecto de confirmación.** En un conjunto independiente de desarrollo, estimar por estrato la fracción de discordancias con referencia validada, sin usar la dirección de las diferencias para escoger el tamaño. Usar un límite superior prudente de esa fracción para planificar. Antes de evaluar el conjunto reservado, registrar candidato, versiones, unidad, tasa de exclusión prevista, familia de pruebas, márgenes y tamaño fijo. Verificar así la viabilidad. Si faltan grupos, informar los intervalos y limitar la conclusión al dominio cubierto. Evitar añadir tandas hasta que aparezca significación.
4. **Aplicar cada criterio a la unidad correcta.** Para el contexto, guardar la tabla pareada completa, el intervalo de la diferencia y el resultado frente al margen. Mantener McNemar y Holm para las comparaciones de diferencias previstas. Para fidelidad y omisiones, preservar la agrupación de unidades por dictado o sesión al remuestrear. Estratificar oportunidades de permisos y órdenes rectificadas. Para la estabilidad incluir el orden de las cláusulas, todas las parejas de repeticiones y las perturbaciones previstas.
5. **Revisar también Puerta 2 antes de ejecutarla.** Los 120 encargos y las 25 sesiones iniciales solo dan una resolución de 0,83 y 4 pp, respectivamente, para tasas binarias por encargo o sesión. Como ejemplo, cinco mejoras sin pérdidas en 120 casos superan 4 pp pero McNemar bilateral exacto da 0,0625 antes de Holm. Para tokens, turnos y la sonda del séptimo turno, dimensionar con las diferencias pareadas entre encargos o sesiones, su dispersión y el número de contrastes. Siete turnos de cada sesión no generan siete sesiones. Hasta superar Puerta 1 sigue sin autorizarse el paso a Puerta 2.

## Reproducción sin modelos ni datos privados

El primer comando imprime las tablas de sensibilidad y los límites sin leer datos. El segundo cuenta los grupos del ZIP público descargado desde el depósito universitario. El archivo debe mantenerse fuera de Git y el programa comprueba su huella antes de leerlo.

```sh
python3 scripts/plan_sample_size.py
python3 scripts/count_canard.py .local/CANARD_Release.zip
```
