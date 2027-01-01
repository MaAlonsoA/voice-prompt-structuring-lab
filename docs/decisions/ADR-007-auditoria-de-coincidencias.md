# ADR-007 · Comprobación de coincidencias en las salidas ya existentes

**2027-01-01** · Diagnóstico de H1.1 y H1.2 motivado por [ADR-006](ADR-006-pruebas-de-los-indicadores.md). Se fija tras leer los resultados sintéticos y antes de calcular los recuentos siguientes. Ningún cambio en el protocolo, las respuestas o las puntuaciones.

## Pregunta y alcance

¿Hay coincidencias que requieran revisión en las ocho salidas ya almacenadas de 150 entradas y las cinco condiciones de 60 seguimientos? Buscar contraejemplos mecánicos en el banco congelado. No llamar pérdidas, cambios de intención ni escaladas a simples discrepancias de cadena. Solo se exportan recuentos.

1. Reproducir los resultados de LIEC y PER. Para cada literal detectado por el procedimiento del piloto, comprobar si existe una aparición exacta y delimitada **en el origen**. Evitar clasificar extractos del interior de un identificador como literales autónomos. Una frontera de palabra exige que el carácter vecino no sea letra, número ni guion bajo cuando ese extremo del literal sea alfanumérico. Para números impedir además su coincidencia parcial con otro número decimal. Para opciones de línea de comandos impedir un guion de continuación. No imponer insensibilidad a las mayúsculas.
2. Entre esos literales elegibles y aceptados por la regla original, contar la ausencia de esa coincidencia delimitada en la salida. Separar coincidencia por subcadena exacta, cambio solo de mayúsculas/minúsculas, cambio de separador decimal y otras normalizaciones. Informar por unidades y por entradas. Para revisar la vigencia, separar coincidencias en la referencia activa, en la retirada exclusivamente o en ninguna. La referencia es provisional.
3. En los orígenes comprobar cuántos textos adicionales activarían alguna de las siete etiquetas de permisos del piloto si la búsqueda de patrones se hiciera también tras normalizar tildes y caja. Contar también negaciones genéricas que el indicador no usa. No equiparar estas negaciones con permisos. Sin recalcular PER con las señales nuevas.
4. En los seguimientos comprobar anclas que el indicador da por conservadas en la cadena normalizada, pero que solo existen dentro de otras palabras. Declarar por separado ausencia de ancla reconocida, pérdida señalada por DCR y coincidencia parcial.
5. Contrastar cada salida con su original en ambos órdenes, verificando simetría de presentación sin invertir la dirección de la comprobación. El control de identidad debe producir cero discrepancias entre los literales elegibles y cero anclas parciales. Se verifica la correspondencia de los recuentos previos antes de interpretar el desglose.

Un resultado nulo es informativo. Los ejemplos construidos demuestran posibilidad de fallo. Comprobar si el mecanismo aparece en este banco impide atribuírselo a los modelos sin evidencia. La asociación de los permisos con objetos y el alcance de las negaciones necesitan una referencia independiente.
