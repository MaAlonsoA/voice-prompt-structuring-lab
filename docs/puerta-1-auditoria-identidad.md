# Puerta 1 · ¿Puede el evaluador reconocer una copia exacta?

**1 de enero de 2027** · Diagnóstico exploratorio del [piloto](puerta-1-piloto-v2.md) · [Plan anterior al diagnóstico](decisions/ADR-005-diagnosticos-puerta-1.md) · [Recuentos](../registry/gate1_identity_audit.json)

**Sí hay fallos de medición.** El procedimiento rechazó 4 de 59 unidades limpias y 83 de 391 fragmentos del bruto cuando el documento y el fragmento eran el mismo texto. Es imposible que se haya borrado una palabra en esa comparación. El problema afecta al uso de este verificador de respaldo factual para decidir si una instrucción se perdió. Los controles de identidad no estiman cuántos errores comete ante una paráfrasis o una orden revocada.

## Una frase frente a dos documentos

Se puntuó cada fragmento frente al documento completo que lo contenía y frente a una copia idéntica de sí mismo. La tabla describe cómo se distribuyen las **alarmas**. Las columnas de desaparición y aparición indican qué sucede al aislar el fragmento. El modelo no ve el nombre del método. Cada par se presenta en ambos órdenes con orientación inicial aleatoria.

| Control | Textos | Fragmentos | Alarma en ambas versiones | Desaparece al aislar | Aparece al aislar | Sin alarma en ambas |
|---|---:|---:|---:|---:|---:|---:|
| Unidades de textos limpios | 30 | 59 | 3 | 7 | 1 | 48 |
| Fragmentos del bruto | 150 | 391 | 73 | 69 | 10 | 239 |
| Comienzo de la respuesta de referencia | 60 | 60 | 0 | 1 | 1 | 58 |

- **Texto limpio.** Las 10 alarmas en el documento completo afectan a 9 textos. Las 4 alarmas de identidad afectan a 4 textos. Las dos medidas se concentran en IFEval, con 10 y 4 entre 44 unidades. El otro origen aporta 15 unidades sin alarmas.
- **Bruto.** Hay 142 alarmas en 88 textos completos y 83 en 70 textos cuando se presenta el fragmento aislado. Entre los fragmentos públicos hay 62 de 135 frente a 52 de 135. En el estrato privado hay 80 de 256 frente a 31 de 256. Idioma, longitud y tipo de tarea están mezclados.
- **Seguimientos.** La referencia dio 59 coincidencias de 60 en ambas condiciones, pero cambió la identidad del caso rechazado. Al extraer las dos primeras frases se normalizan saltos o espacios. Solo 21 de 60 fragmentos eran subcadenas exactas de la respuesta completa. La comparación aislada sí era idéntica en los 60. La comprobación no valida la respuesta de referencia ni la resolución del referente.

Los 59 y los 391 fragmentos completos estaban contenidos literalmente en sus documentos de origen. Ningún control superó los recortes de 550 caracteres de fragmento ni de 3.000 caracteres de documento. Ninguna etiqueta de estos pares cambió al invertir su orden dentro del lote. Un clasificador puede ser consistente y equivocarse.

### Forma superficial de la frase

Se usó una lista fija de inicios de instrucción en inglés. Los fragmentos terminados en interrogación se clasificaron primero. Los recuentos de cada fila son unidades de un conjunto reducido de documentos y pueden estar correlacionados.

| Forma en textos limpios | Unidades | Alarmas con documento | Alarmas con copia idéntica |
|---|---:|---:|---:|
| Termina en interrogación | 5 | 2 | 1 |
| Empieza por una palabra de la lista | 24 | 5 | 3 |
| Resto | 30 | 3 | 0 |

Las cuatro alarmas de identidad caen en los dos primeros grupos. Al pertenecer todas a una sola fuente, todavía no se puede atribuir el fallo a la forma interrogativa o imperativa. Una forma de contrastarlo es mantener fija la proposición y variar el tipo de enunciado en varios idiomas.

## Reproducción del piloto y efecto de los lotes

Con el orden y el tamaño de lote originales se reprodujeron los 16 recuentos de las dos métricas de fidelidad, los cinco de contexto y las 142 alarmas del bruto. Se reutilizaron las respuestas originales. Reproducir el recuento no garantiza que coincida cada etiqueta.

En la presentación por pares se mezclaron documentos de ambos métodos y se barajaron las entradas. Al invertir las posiciones dentro de cada par se mantuvieron las etiquetas. Entre el orden original y los lotes reorganizados, en cambio, aparecieron diferencias. La tabla separa ambas ejecuciones. Los dos últimos campos se calculan **solo** en los lotes por pares.

| Configuración | Unidades aceptadas en el orden inicial / 368 | Aceptadas en pares / 368 | Alarmas en limpio inicial → pares / 59 | Alarmas entre unidades literales en limpio | Alarmas entre unidades literales principales |
|---|---:|---:|---:|---:|---:|
| Limpieza léxica | 260 | 262 | 9 → 9 | 9/58 | 29/112 |
| Muesli v15 | 261 | 264 | 9 → 9 | 8/53 | 35/132 |
| Libre 4B | 182 | 186 | 17 → 19 | 6/11 | 3/8 |
| A3 4B | 222 | 223 | 13 → 13 | 11/54 | 42/118 |
| A3 9B | 236 | 239 | 14 → 14 | 8/49 | 34/127 |
| A3 Qwen 4 | 218 | 220 | 8 → 8 | 6/51 | 30/87 |
| A3 familia alternativa | 228 | 231 | 11 → 11 | 5/47 | 33/118 |

La misma línea base en bruto pasó de 264 aciertos a 264 o 265 según los otros documentos del lote. Puede cambiar la longitud de relleno y la ejecución numérica. El diagnóstico no aisló la causa. Una diferencia neta de cuatro tampoco implica que hayan cambiado exactamente cuatro etiquetas. Las cifras de la publicación inicial se mantienen.

**Qué significa para Qwen 4.** Seis de las ocho alarmas en texto limpio afectan a unidades que aparecen literalmente en la salida. Cinco de esas seis pertenecen a textos modificados. Las otras dos alarmas podrían señalar omisión o paráfrasis. Una frase que aparece literalmente también puede haber quedado bajo una negación, dentro de una cita o como una orden revocada. Descontar seis alarmas automáticamente produciría una métrica sin validar.

## Qué queda demostrado y qué queda pendiente

1. Estos contraejemplos bastan para rechazar la interpretación de cada alarma como prueba de pérdida. No permiten estimar la tasa de pérdida real de ningún método.
2. Quedan por medir sensibilidad a errores conocidos y especificidad ante reformulaciones válidas. Hay que separar presencia del texto, vigencia de la orden, alcance de los permisos y resolución del referente.
3. Los fragmentos de una misma entrada, los dos órdenes y las repeticiones del verificador no añaden conversaciones. El [plan de confirmación](decisions/ADR-003-potencia-y-confirmacion.md) sigue pendiente. La Puerta 2 continúa bloqueada.

## Trazabilidad

Registros EXP-P23 y EXP-P24, revisión de ejecución [49923bb](https://github.com/MaAlonsoA/voice-prompt-structuring-lab/commit/49923bbaa5af942cde7dff4dc2ab672d28fb88d5). El [código](../src/eval/identity_audit.py) usa la revisión fijada del [verificador](../src/eval/minicheck_tokens.py) en bf16 con lotes de cuatro. Los [tests de integridad](../tests/test_identity_results.py) verifican las celdas, los denominadores y la reproducción de las cifras originales. No se exportan textos ni etiquetas individuales.
