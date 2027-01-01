# ADR-005 · Diagnósticos pendientes de la Puerta 1

**Fecha** · 2027-01-01. **Alcance** · Implementación y análisis exploratorio de H1.1 a H1.4 del [protocolo autorizado](../fase-0-protocolo-laboratorio.md). Se fija tras el piloto y antes de obtener estos nuevos desgloses. Sin cambios de umbral, sin muestra de confirmación y sin Puerta 2.

## 1. Qué está midiendo el verificador

El control de identidad registró diez alarmas entre 59 unidades literalmente presentes en 30 textos limpios. Esta señal motivó el diagnóstico. Por eso las comparaciones posteriores son exploratorias.

1. Reproducir la clasificación original en su orden y tamaño de lote, sin regenerar respuestas. Contrastar los recuentos con el registro del piloto. Conservar cualquier discrepancia.
2. En esos mismos controles comparar cada unidad frente al documento original completo y frente a sí misma. Repetir invirtiendo el orden de cada par, con la posición inicial aleatorizada y semilla fija. El verificador recibe únicamente el documento y el fragmento. Registrar por separado las clasificaciones que cambien entre presentaciones. Una alarma cuando ambos textos son idénticos es un fallo del procedimiento como detector de borrado.
3. Separar las dos fuentes. Para describir la forma superficial de las frases, separar las que terminan en interrogación, las que empiezan por un verbo de instrucción de una lista inglesa fija en el código y el resto. Es una heurística. No atribuir un efecto causal a la gramática, al idioma ni a la longitud.
4. Reproducir las alarmas de fragmentos sin respaldo en el bruto. Contar cuántos están literalmente presentes. Repetir la verificación de identidad sobre los fragmentos. Separar entradas públicas y privadas y contar documentos, no solo unidades.
5. Examinar los 60 seguimientos. Comparar las dos primeras frases de la respuesta de referencia contra esa misma respuesta y contra sí mismas. Una referencia puede ser errónea aunque el verificador dé por buena la autocoincidencia.
6. Para cada salida de los controles limpios y del banco principal, separar alarmas con copia literal, cambios de etiqueta frente al bruto y ausencia de cadena literal. Una cadena ausente admite una paráfrasis válida. Una cadena presente puede haber cambiado de vigencia. Mantener íntegras las métricas históricas. No recalibrar con esta muestra.

## 2. Qué estabilidad se puede medir

Se completa la comprobación de H1.3 sobre las 150 entradas fijas. El piloto inicial contó solo 30 y comparó la primera representación con las siguientes sin el orden. Para el análisis principal de repetición se usa la configuración de Qwen 4 con gramática obligatoria y su control de reescritura libre con el mismo modelo. Se registra por separado una réplica del procedimiento con Qwen3.5-9B. Las comparaciones entre motores y modelos siguen siendo descriptivas.

- Diez generaciones independientes de caché de respuesta, con temperatura cero, semilla fija, orden de entrada y parámetros de generación constantes por configuración. Sin reutilizar salidas del piloto como si fueran repeticiones nuevas. El paso directo es parte de la política A3 y se desglosa.
- EOS exige igualdad exacta del texto final en las diez ejecuciones. CSA usa las 45 parejas de cada entrada, con identificador de cláusula, estado, categoría y clave de orden. Se registra la representación después de las comprobaciones y la concordancia antes de repararlas solo donde esté disponible. La reescritura libre carece de categorías. Reportar por separado textos reenviados, errores de análisis, retornos al original y reparaciones. No contar las repeticiones como conversaciones.
- Para la perturbación, alternar una única coma y un punto interiores seguidos de espacio, fuera de fragmentos técnicos y evitando abreviaturas y cifras. Elegir la primera posición admisible, omitir si no la hay. Exigir que la secuencia de palabras no cambie. Comparar con la primera ejecución del original. Comparar también la entrada original consigo misma en el mismo lote de control para estimar variación de ejecución. Separar alteración tipográfica, cambio de palabras y cambio de segmentación. No llamar pérdida de intención a un simple cambio de palabras.
- Los pares de estímulos se presentan en ambos órdenes con orientación inicial aleatoria reproducible. Una perturbación puede cambiar la interpretación legítima del texto. No aplicar el umbral de igualdad exacta previsto para repeticiones idénticas a entradas diferentes. Si la segmentación cambia, una misma etiqueta numérica puede referirse a otro contenido.
- Para comparar la estabilidad binaria de ambos métodos se publican las cuatro celdas, el contraste pareado de Wilcoxon previsto, si es calculable, y el intervalo de remuestreo por entrada. Si no queda ninguna diferencia no nula se indica que el contraste de rangos no aporta evidencia. La generalización sigue limitada por el piloto y su composición.

## 3. Límite de inferencia

Los controles automáticos anteriores verifican mecanismos y detectan contraejemplos. No sustituyen la revisión humana ciega ni la confirmación independiente propuesta en [ADR-003](ADR-003-potencia-y-confirmacion.md). Los datos por entrada permanecen en el nodo autorizado. Solo se exportan recuentos agregados y estadísticos. Si la sesión se interrumpe, conservar el estado de cada corrida y distinguir resultados completos de parciales.
