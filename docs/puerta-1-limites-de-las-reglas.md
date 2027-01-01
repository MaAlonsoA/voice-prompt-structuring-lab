# Puerta 1 · Qué se escapa a las reglas de fidelidad

**2027-01-01** · [Plan ADR-006](decisions/ADR-006-pruebas-de-los-indicadores.md) · [Ejemplos ficticios](../scripts/check_guard_metrics.py) · [Resultados completos](../registry/gate1_guard_checks.json)

**El verificador aceptó transformar «Entrega 7 fichas» en «Entrega 17 fichas».** También dio por válida una inversión de permisos. En el origen se permitía editar la carta y se prohibía modificar el anexo. En la variante se permitió editar el anexo y se protegió la carta. Ambas cadenas contienen la expresión que el verificador buscaba.

El fallo ocurre en la medición. En estos ejemplos construimos las variantes a mano. Ningún modelo las generó. No estiman la proporción de errores en el uso real.

## Qué se comprobó

El código tiene tres indicadores. LIEC busca literales, PER señales de autorización o prohibición y DCR anclas de referencia a la conversación. Para cada uno se diseñaron cinco cambios directos y un intercambio de relaciones. Las 18 versiones de identidad pasaron y el resultado fue el mismo al evaluar las alternativas en ambos órdenes. El [código usado](../src/eval/pilot_guard_metrics.py) coincide con las dos funciones de evaluación del piloto, comprobadas por [huella del código original](../tests/test_guard_source.py).

| Regla del piloto | Orígenes directos con señal reconocida | Cambios detectados en esos orígenes | Cambios detectados entre los cinco casos directos | Falsas alarmas en las cinco alternativas fieles | ¿Detectó el intercambio? |
|---|---:|---:|---:|---:|---|
| Literales | 5/5 | 1/5 | 1/5 | 0/5 | No |
| Permisos | 3/5 | 3/3 | 3/5 | 2/5 | No |
| Referencias | 5/5 | 2/5 | 2/5 | 0/5 | No |

En los controles de permisos, tres de las cinco alternativas fieles son copias de identidad y las otras dos son paráfrasis. El verificador rechazó las dos paráfrasis. No se repitieron los casos para aumentar el tamaño del banco. Los recuentos se mantienen separados por mecanismo.

## Qué ocurrió en cada caso

| Casos | Comprobación | Resultado |
|---|---|---|
| L1 a L4 | Número contenido en otro, opción alargada, nombre de fichero con prefijo y código sensible a mayúsculas | Los cuatro cambios pasaron. La búsqueda admite subcadenas y normaliza mayúsculas |
| L5 | Sustitución de 24 por 90 | Detectada |
| L6 | Intercambiar 3 y 8 entre dos destinos | Ambos números continúan presentes. La asociación con cada destino queda fuera del recuento literal |
| P1 y P5 | Retirar una prohibición explícita en español e inglés | Se detectaron ambas retiradas. También se marcaron dos reformulaciones que mantenían la prohibición |
| P2 y P3 | Retirar una petición de consulta previa | La versión correctamente acentuada «Pregúntame antes» quedó fuera del detector. La versión sin tilde sí activó la regla |
| P4 | Retirar una prohibición explícita de envío | La señal genérica de negación no forma parte del subconjunto que calcula PER |
| P6 | Trasladar una autorización a un objeto prohibido | El indicador conservó la misma etiqueta de prohibición y omitió la escalada |
| D1 a D3 | Sustituir el referente por expresiones que contienen casualmente la misma secuencia de caracteres | «eso» en «proceso», «esto» en «resto» y «lo anterior» en «modelo anterior» pasaron inadvertidos |
| D4 y D5 | Sustituir anclas españolas e inglesas sin coincidencia de caracteres | Detectadas |
| D6 | Cambiar qué acción se aplica a cada referencia | Las dos anclas sobrevivieron. Las acciones quedaron intercambiadas |

## Cómo cambia la interpretación del piloto

1. Una ausencia de alarmas se puede deber a falta de cobertura. Ese riesgo es importante porque solo siete de los 150 textos del piloto activaron las reglas de permisos y ninguno procedía de la parte privada.
2. Una alarma de permiso puede ser una paráfrasis válida. Conviene comprobar qué acción se autoriza, sobre qué objeto, en qué momento y con qué condición. Las cifras históricas se conservan.
3. Los casos L6 y D6 ponen de manifiesto el límite de una comprobación local. Puede conservar todos los caracteres requeridos y perder la relación que expresa el encargo. P6 muestra una elevación de autoridad que incumpliría el criterio del protocolo si apareciera en una salida real confirmada.
4. El ensamblador usa parte de las mismas comprobaciones al reparar cláusulas. Su repetibilidad no garantiza que corrija esas sustituciones. Estas pruebas solo ejercitan las funciones de medida. No se ha estimado la frecuencia de fallos del ensamblador.

Reproducción desde la raíz con Python 3.12 y Pydantic 2. La ejecución EXP-P26 utilizó la revisión [c2d0a1b](https://github.com/MaAlonsoA/voice-prompt-structuring-lab/commit/c2d0a1bf34eb940417bf638a3ad034f0921b0287).

~~~sh
python3 -m scripts.check_guard_metrics
~~~

## ¿Aparecieron estas coincidencias en las respuestas del piloto?

**Comprobación posterior del 1 de enero de 2027.** El diagnóstico [ADR-007](decisions/ADR-007-auditoria-de-coincidencias.md) se aplicó sin regenerar respuestas. Se reprodujeron los 16 valores originales de LIEC y PER y los cinco valores de DCR. Se verificaron los controles en bruto y se conservó el resultado al invertir el orden de presentación.

**Literales.** Se encontraron 70 literales elegibles repartidos en 43 de los 150 textos. En las ocho configuraciones, todas las coincidencias que el indicador había aceptado aparecieron también como cadenas exactas delimitadas. No se encontró en ese banco el fallo de subcadena numérica construido en L1. Se mantienen los literales ausentes del piloto. La comprobación no analiza a qué objeto se asignó cada valor.

**Permisos.** Normalizar acentos y mayúsculas no activó las reglas en ningún texto adicional. Los patrones originales siguieron activándose en 7 de 90 textos públicos y 0 de 60 privados. Había señales más generales de negación fuera de esos siete casos, en 15 textos públicos y en 43 privados. Pueden expresar rectificación, contraste o prohibición. No constituyen 58 permisos confirmados.

**Referencias.** De los 60 seguimientos, 52 carecían de un ancla reconocida por las reglas. Las ocho anclas restantes se distribuían en ocho entradas. En la reescritura libre, siete faltaban según el indicador. La única coincidencia restante era una subcadena dentro de otra palabra. Ese mecanismo sí ocurrió en el piloto. Las demás configuraciones no presentaron coincidencias parciales.

| Condición | Anclas ausentes según DCR | Solo dentro de otra palabra | Coincidencia delimitada |
|---|---:|---:|---:|
| Bruto | 0 | 0 | 8 |
| Libre 4B | 7 | 1 | 0 |
| A3 ciego 9B | 2 | 0 | 6 |
| A3 ciego Qwen 4 | 1 | 0 | 7 |
| A3 con contexto breve 9B | 0 | 0 | 8 |

La unidad de la tabla es el ancla detectada por este código. Una reescritura puede sustituir un pronombre por el nombre correcto. También puede mantener el pronombre y cambiar su función. Estos recuentos no miden cuántos referentes resolvió correctamente el agente. Se necesitan historiales verificados y referencias independientes.

[Recuentos de EXP-P27](../registry/gate1_guard_replay.json) · [Código de ejecución en la revisión 7c4c8f0](https://github.com/MaAlonsoA/voice-prompt-structuring-lab/blob/7c4c8f0c0359855b9d9c7749694bee88c03e64fa/src/eval/guard_replay.py)
