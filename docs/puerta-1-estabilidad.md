# ¿Qué cambia al repetir un dictado idéntico?

**Puerta 1 · H1.3 · 1 de enero de 2027** · [Plan de repetición](decisions/ADR-005-diagnosticos-puerta-1.md) · [Cruce de concurrencia](decisions/ADR-008-concurrencia-y-estabilidad.md) · [Criterios de lectura](decisions/ADR-011-lectura-estabilidad.md)

**Qwen 4 con hasta cuatro peticiones simultáneas incumple los dos umbrales de determinismo.** La estructura mejoró la repetibilidad frente a reescribir libremente con el mismo modelo. Entre las 98 entradas que sí consultaron al extractor, solo 30 dieron el mismo mensaje diez veces y siete de esas 30 conservaron el original. Esta prueba evalúa estabilidad textual. Una salida variable puede mantener la intención y una salida constante puede equivocarse siempre.

## Qué cuenta como un caso

Se repite el mismo banco de 150 entradas del [piloto](puerta-1-piloto-v2.md), 90 públicas y 60 privadas. Hay 21 entradas de al menos 80 palabras. Las dos poblaciones contienen tipos de tareas y proporciones de textos largos diferentes. Cada entrada cuenta una vez por método. Sus diez rondas y las 45 parejas de rondas sirven para medir repetibilidad. No multiplican la muestra.

- **Salida idéntica (EOS).** Las diez versiones finales de una entrada coinciden byte a byte. En A3 se compara el mensaje compilado. En la reescritura libre se retira el bloque de razonamiento. El umbral del protocolo es el 95 %, al menos 143 de 150.
- **Palabras estables.** Coincide la secuencia de palabras tras ignorar mayúsculas y puntuación. En A3 se excluyen las cabeceras introducidas por el compilador. Un cambio de palabras puede ser una paráfrasis válida.
- **Concordancia de categorías (CSA).** Para cada cláusula se consideran su identificador de origen, vigencia, categoría y clave de orden. Para cada entrada se promedia el F1 sobre los 45 pares de rondas. Se promedian después las entradas, con igual peso. El umbral es el 98 %. También se indica el resultado antes de las protecciones si se han podido analizar al menos dos estructuras de la entrada. La reescritura libre no produce esas categorías.

La ruta A3 envía directamente 52 originales. Otras 98 entradas requieren una llamada al modelo y algunas pueden volver también al texto recibido. El desglose de esas 98 se define antes de generar la primera respuesta. Para comparar la reescritura libre, que sí consulta el modelo en las 150, se conservan los mismos estratos.

## EXP-P31 · Qwen 4 en el modo del piloto

[Informe agregado](../registry/gate1_stability_q4.json) · Las dos columnas de estabilidad de palabras se calculan sobre el mismo conjunto que las de igualdad exacta.

| Entradas | A3 idéntico | Libre idéntico | A3 palabras estables | Libre palabras estables | CSA de A3 |
|---|---:|---:|---:|---:|---:|
| Todas | 82/150 | 1/150 | 100/150 | 1/150 | 92,96 % |
| Consulta del extractor | 30/98 | 0/98 | 48/98 | 0/98 | 89,22 % |
| Paso directo en A3 | 52/52 | 1/52 | 52/52 | 1/52 | 100 % |
| Al menos 80 palabras | 3/21 | 0/21 | 6/21 | 0/21 | 86,82 % |
| Públicas | 68/90 | 1/90 | 75/90 | 1/90 | 96,55 % |
| Privadas | 14/60 | 0/60 | 25/60 | 0/60 | 87,57 % |

El 54,67 % de igualdad exacta de A3 tiene un intervalo descriptivo del 95 % de 46,00 a 62,00 %. La CSA de 92,96 % tiene un intervalo de 90,68 a 94,74 %. Los umbrales eran 95 % y 98 %, respectivamente. Las 52 entradas de paso directo son públicas, por lo que la diferencia entre fuentes mezcla la composición y el enrutamiento. El estrato largo sigue siendo pequeño.

De las 980 llamadas estructuradas, las 980 produjeron una estructura analizable, 101 se repararon y 70 terminaron en paso directo tras la llamada. Ninguna alcanzó el límite ni requirió un retorno por fallo. La CSA de las 98 entradas con consulta pasó del 89,02 % antes de verificar al 89,22 % después. Una gramática válida en todas las llamadas es compatible con cambios de asignación, orden o contenido. La reescritura libre alcanzó el límite en dos de sus 1.500 llamadas.

| Igualdad exacta en las diez rondas | Ambos | Solo A3 | Solo libre | Ninguno | Diferencia A3 menos libre | IC descriptivo del 95 % |
|---|---:|---:|---:|---:|---:|---:|
| 150 entradas | 1 | 81 | 0 | 68 | +54,00 pp | +45,33 a +61,33 pp |
| 98 con consulta a A3 | 0 | 30 | 0 | 68 | +30,61 pp | +21,43 a +38,78 pp |

En las 150 entradas, el estadístico de rangos es cero y la probabilidad bilateral sin ajustar es 8,27 × 10⁻²⁵. Para el ajuste de Holm de [ADR-011](decisions/ADR-011-lectura-estabilidad.md) se espera la réplica con 9B. El contraste recoge cuántas veces es más estable una alternativa que la otra en este banco. La decisión de paso utiliza los umbrales absolutos.

## Qué mide el control de puntuación

En 96 de los 150 mensajes se pudo intercambiar una coma interior por un punto o viceversa sin cambiar las palabras. En 82 cambió la segmentación y en 14 se mantuvo. Las otras 54 entradas siguen en la prueba de repetición. Para cada pareja se alternó el orden de las dos versiones, original y perturbada, y se repitió en orden inverso.

Se registra por separado la **inestabilidad del control** cuando el original difiere de sí mismo entre presentaciones. Un **cambio estricto** exige que coincidan las dos versiones del original y su primera ejecución independiente, que coincidan las dos presentaciones del texto perturbado y que difieran las secuencias de palabras de ambos grupos. Una salida variable puede impedir que se observe un solo cambio estricto. Una frontera de oración también puede cambiar legítimamente el sentido. El indicador no distingue ambas causas ni mide por sí mismo pérdida de intención.

| Qwen 4 · palabras sin cabeceras | Control inestable | Variante inestable | Cambio estricto |
|---|---:|---:|---:|
| A3 · todas las elegibles | 26/96 | 29/96 | 17/96 |
| A3 · con consulta | 26/79 | 29/79 | 17/79 |
| A3 · cambian las fronteras | 23/82 | 27/82 | 16/82 |
| A3 · se mantienen las fronteras | 3/14 | 2/14 | 1/14 |
| A3 · al menos 80 palabras | 11/21 | 12/21 | 5/21 |
| Reescritura libre | 82/96 | 88/96 | 0/96 |

En la reescritura libre, 91 de 96 controles difieren de la primera ejecución en al menos una presentación. El cero de la última celda resulta poco informativo. En A3, una variante llegó al límite de generación y una requirió retorno al bruto. Entre los 14 casos en que se conservaron las fronteras, cuatro cambiaron categorías al comparar ambas puntuaciones en los dos órdenes.

## Reproducibilidad

La serie de Qwen 4 usa los dos fragmentos UD-IQ4_XS de Qwen4-35B-A3B en el motor del piloto con cuatro ranuras, contexto total de 16.384, hasta cuatro llamadas concurrentes, semilla 42, temperatura cero y tope de 900 tokens. La petición desactiva la caché de prefijo y el razonamiento generado. La rama A3 impone la gramática del esquema. La rama libre utiliza otro mensaje de sistema, otro formato de salida y carece de las protecciones de A3. La diferencia entre ramas incluye todos estos componentes.

La [implementación](../src/eval/stability_runner.py) fija las revisiones de los pesos. Los [indicadores](../src/eval/stability.py) calculan los intervalos mediante 10.000 remuestreos por entrada. Un intervalo degenerado señala varianza empírica cero. Los contrastes e intervalos describen este piloto. Se desconocen algunas dependencias entre entradas y varios casos comparten un mismo lote de generación. La equivalencia entre conversaciones reales requiere otro diseño.

Cada informe pasa por la [verificación de estructura y recuentos](../scripts/verify_stability_report.py). Para los motores con estado de reanudación, un [segundo programa](../scripts/verify_stability_state.py) reconstruye el acuerdo con la distancia entre histogramas y comprueba los resultados contra las firmas conservadas en el nodo de cálculo. La reproducción exacta del banco privado queda limitada al entorno autorizado. Solo se publican estadísticas agregadas.

EXP-P31 se ejecutó en la revisión `f1e6ab8`. Se completaron las 24 etapas sin reanudación. El recuento independiente de la revisión `b53cc82` reprodujo los totales de igualdad, concordancia y tablas pareadas. Con Python 3.12 se pueden validar los agregados sin acceso al banco.

```sh
python3 -m scripts.verify_stability_report registry/gate1_stability_q4.json
```
