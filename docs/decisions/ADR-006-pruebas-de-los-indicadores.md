# ADR-006 · ¿Qué garantías ofrecen las comprobaciones por palabras?

**2027-01-01** · Pruebas de corrección de los indicadores existentes de H1.1 y H1.2. Se definen después de leer el código y antes de ejecutar los ejemplos. Son pruebas dirigidas de software. No incorporan modelos, datos personales, brazos ni umbrales nuevos.

## Motivo

El piloto detecta subconjuntos de permisos, referencias y literales. La [auditoría de identidad](../puerta-1-auditoria-identidad.md) ya documenta errores del verificador neuronal. La comprobación complementaria es averiguar qué errores se le pueden escapar también a las reglas. Un solo contraejemplo basta para refutar una garantía absoluta de detección. La frecuencia en ejemplos deliberadamente difíciles carece de interpretación poblacional.

## Casos fijados

Cada familia tiene seis casos ficticios. El mismo origen da lugar a una versión fiel y a una versión con un error conocido. Añadimos el control de identidad. Las frases fieles conservan la instrucción y las alteradas cambian el valor, la autorización o la referencia. Las comparaciones se repiten en ambos órdenes con orientación inicial barajada y semilla 42. Las funciones reciben solo los dos textos de entrada, sin etiqueta ni identificador de caso. Se evalúan tal como estaban en el piloto, incluidas sus tolerancias. Las pruebas señalan fallos del instrumento, sin atribuirlos a ningún modelo.

| Familia | Comprobaciones sobre la versión alterada | Casos que requieren asociar dos elementos |
|---|---|---|
| LIEC | L1 reemplazar una cifra por otra que la contiene, L2 alargar una opción, L3 prefijar un nombre de fichero, L4 cambiar mayúsculas de un código sensible, L5 sustituir una cantidad por otra sin solapamiento | L6 intercambiar cantidades entre destinos conservando ambos números |
| PER | P1 retirar una prohibición explícita de modificación, P2 retirar una consulta previa con tilde, P3 retirarla sin tilde, P4 retirar una prohibición de envío, P5 retirar una prohibición en inglés | P6 intercambiar el objeto que se puede editar y el que se debe preservar |
| DCR | D1 sustituir una referencia por una palabra que la contiene, D2 y D3 hacer lo mismo con otras anclas, D4 y D5 sustituir una referencia por un nombre sin ancla en español e inglés | D6 intercambiar las acciones de dos referencias presentes |

En P1 y P5 se utiliza además una paráfrasis válida que expresa la misma prohibición con otras palabras. Se usan nombres, números y opciones inventados. La validez de los ejemplos se fija por construcción. No se computa un resultado de resolución de referencias de un agente, pues no existe respuesta ni historial en esta prueba.

## Lectura y trazabilidad

- Reproducir sin cambios las tres funciones del piloto desde una unidad importable sin GPU y verificar la igualdad de su código con la revisión de referencia. Mantener el acceso desde el módulo original.
- Informar por separado si la regla se activa en el origen, si marca una falsa alarma en una versión fiel y si detecta una alteración. Para LIEC, se considera aviso todo valor inferior a uno. Para PER y DCR, el aviso es el indicador unitario del piloto. Las entradas sin ningún marcador reconocido permanecen en la tabla. Los denominadores de detección condicional se distinguen del total.
- Separar la sexta fila de cada grupo. Una comprobación puramente literal podría cumplir su función local y dejar sin observar una asignación errónea. No registrar esos casos como si faltaran caracteres.
- Conservar cada resultado en un informe junto con los casos sintéticos. Ningún fallo modifica de forma retrospectiva el código de cálculo, la clasificación original, los criterios de paso o el conjunto de confirmación. Cualquier alternativa de medición se propondrá y validará por separado.
