# ADR-014 · ¿Qué cambia al invertir el orden de las fichas?

**1 de enero de 2027 · Diagnóstico dentro de la calibración autorizada de ADR-012.** Motivación posterior a [EXP-P33](../puerta-1-calibracion-es.md), antes de obtener las lecturas cruzadas. No se toca el criterio de continuación. R1 sigue bloqueada aunque se localice una causa corregible.

## Qué queda mezclado en las dos presentaciones

En 507 de 1.800 versiones cambió la interpretación del lector. A la vez que se intercambiaba el objeto preguntado primero, se invertía el orden de las seis variantes dentro de cada situación. Esto cambiaba la posición de los mensajes en el lote y, en ocasiones, sus vecinos. Una diferencia entre las dos presentaciones admite explicaciones distintas. La primera corrida conservó los recuentos públicos y las decisiones separadas para revisión humana. Para recuperar las comparaciones de estado es preciso reproducir las dos presentaciones.

## Recuento exploratorio fijado antes de repetir

Mantener los mismos 300 casos, claves, 1.800 versiones, lector, instrucciones, tamaño de lote, semilla, selección voraz, código de lectura y tope. Repetir las dos condiciones originales y añadir los dos cruces. Las 7.200 inferencias de diagnóstico vuelven a medir los mismos textos.

| Bloque | Orden de consulta por texto | Plan de colocación de textos en lotes |
|---|---|---|
| AP | Inicial aleatorizado | Primero |
| BQ | Inverso al inicial | Segundo |
| BP | Inverso al inicial | Primero |
| AQ | Inicial aleatorizado | Segundo |

1. Reproducir EXP-P33 con AP y BQ y comprobar la igualdad de **todo el informe agregado**. Publicar cualquier discrepancia. No usar la nueva serie para sustituir la original. El código de los 30 pares se comprueba por separado en el nodo, sin publicarlo.
2. Contar discrepancias de estado en las seis parejas de bloques. AP con AQ y BP con BQ mantienen el mismo mensaje y consulta. AP con BP y AQ con BQ mantienen el mismo plan de colocación. AP con BQ y BP con AQ cambian ambos factores. Informar separadamente cambios de cantidades, de reglas y de ambos. Separar respuestas inválidas.
3. Identificar cuándo una discrepancia se explica exactamente por intercambiar de objeto las dos parejas de cantidad y regla. Comparar también por separado los intercambios puros de cifras o de reglas. Una coincidencia con este patrón describe la salida. No identifica el razonamiento interno del modelo.
4. En las 300 prohibiciones omitidas, contar qué valor devuelve cada lectura para el campo retirado. Separar ausencia de regla, veto, autorización, conflicto y lectura inválida. Usar una tabla pareada para AP y BQ. Comparar también aciertos de estado completo cuando el primer objeto de la consulta coincide con el primer nombre mencionado en el texto y cuando no coincide. Comparar dentro de cada texto, sin elegir la orientación favorable para R1.
5. No atribuir causalidad a detalles internos del motor. El plan de colocación fija los textos que comparten lote, pero cambiar la consulta también cambia tokens y podría cambiar la ejecución numérica. Las cuatro pasadas se realizan en un orden fijo. Se informan recuentos descriptivos y no se cambia ningún umbral.
