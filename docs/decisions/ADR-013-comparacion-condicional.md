# ADR-013 · Comparar dos formas de redactar con una sola clasificación

**1 de enero de 2027 · R1 condicional, dentro del piloto de desarrollo autorizado.** Este plan se fija antes de conocer los resultados de [ADR-012](ADR-012-calibracion-es.md). Hay resultados parciales de repetibilidad en otro banco. No se generará una comparación si falla cualquiera de los requisitos de calibración del lector principal.

## Pregunta y control

Una clasificación correcta puede estropearse al redactar. Una clasificación equivocada puede sobrevivir a una copia perfecta. Para distinguir ambos mecanismos, se conserva la misma asignación de cláusulas, su vigencia, relaciones, categoría, orden, formato y modelo. Cambia el contenido textual de cada unidad activa.

1. **Bruto.** Reenviar el texto completo como control de la capacidad del lector sobre el segundo banco.
2. **Copia.** Concatenar los fragmentos de las cláusulas elegidas por el extractor siguiendo sus identificadores en la unidad. Exigir que cada fragmento coincida con su intervalo en la fuente. Las cabeceras, separadores y signos finales que añade el compilador se aplican igual en ambos métodos.
3. **Reescritura.** Usar el campo de texto de la misma unidad, después de las protecciones compartidas del piloto. Registrar cuántas unidades ya se habían reemplazado por texto de la fuente y cuántos mensajes finales son idénticos entre los dos métodos. La pregunta es el efecto incremental de copiar en una arquitectura que ya protege ciertos literales.

## Datos y asignación

Usar 30 escenarios nuevos y diez formas de dictado nuevas. Mantener el cruce de objeto corregido y autorizado, el valor anterior reutilizado en un tercio de los casos y cinco formas largas de al menos 80 palabras. Exigir que los textos, nombres de fichas y combinaciones de cantidades por objeto y valor retirado no se repitan respecto a la calibración. Guardar la huella del banco y su asignación antes de inferir. No consultar transcripciones reales. Los 300 casos son un banco de transferencia sintética con dependencia por escenario y forma.

Generar una sola clasificación por entrada elegible. Usar Qwen 4 del piloto con la gramática obligatoria, temperatura cero, semilla 42, tope de 900 tokens, cuatro ranuras de servidor y una petición en curso. Esta decisión fija un modo de servicio mientras se estudia la inestabilidad de las peticiones simultáneas. No se elige entre varias respuestas. Mantener el orden de los identificadores, las secciones y la puntuación del compilador F2. La única diferencia admisible entre las dos representaciones que se compilan es el texto dentro de las unidades activas.

## Retornos simétricos

- Conservar el filtro previo del piloto. Si el mismo fragmento mezcla una cantidad y su rectificación sin separarse en cláusulas, reenviar el bruto en ambas ramas. La regla operativa busca al menos dos enteros completos en una cláusula y un marcador explícito de rectificación entre ellos. Fijar la lista con el generador del segundo banco antes de ejecutar. Registrar también las lecturas potencialmente difíciles que no active esa regla.
- Aplicar una sola vez la verificación estructural y las protecciones del piloto. Compartir las unidades recuperadas. Si falta la salida, se alcanza el tope, falla el análisis, se indica retorno al bruto, algún fragmento no coincide con la fuente o un mismo origen conserva asignaciones incompatibles, devolver el bruto en las dos ramas. Contar los motivos antes de puntuar y conservar los casos en el denominador.
- Fuera de estos controles, no corregir manualmente la clasificación ni usar la clave semántica para decidir si devolver el bruto. Mantener registro de la cobertura y de las salidas idénticas. Si el texto es idéntico entre ramas, cualquier diferencia de lectura es variación del instrumento.

## Lectura y análisis

El lector principal y sus parámetros quedan congelados en la revisión de calibración. Recibe textos por separado, sin clave ni identidad de sistema. Equilibrar y aleatorizar las seis permutaciones de las tres condiciones con semilla 42. Repetir invirtiendo el orden de las condiciones y el de las fichas. Para cada versión contar por separado conservación íntegra de las cuatro relaciones, discrepancia estable y lectura no resuelta. Registrar alarmas de cantidades, reactivación del valor retirado para el objeto corregido, inversión de autorización, pérdida del veto y autorización positiva sobre la ficha vetada. Son señales contra la clave. Para afirmar un fallo real de permisos se necesita revisar la lectura del caso.

**Desenlace descriptivo principal.** Diferencia entre copia y reescritura en la proporción con las cuatro relaciones correctas en ambas presentaciones, sobre las 300 situaciones. Presentar la tabla pareada de tres por tres, los márgenes de cada método y las dos tablas frente al bruto. Mostrar el rango posible de diferencias si las lecturas sin resolver fuesen favorables a una u otra opción. Desglosar los resultados por tipo de relación, por entrada larga, por reutilización de cifra y por elegibilidad anterior a la inferencia. Publicar las discrepancias en entradas que conservan idéntico texto y las que aparecen aun cuando el bruto se interpreta bien.

Como sensibilidad al agrupamiento, remuestrear la diferencia pareada por escenarios completos y, por separado, por formas completas. En cada eje usar 10.000 remuestreos con reemplazo y semilla 42. Mostrar los percentiles 2,5 y 97,5. Los dos ejercicios dejan fijo el otro eje y con diez formas hay poca información sobre la variedad de lenguaje. No usar estos rangos como prueba de superioridad poblacional. El desempeño del control bruto indica hasta dónde transfiere el lector. Si falla en la entrada original, no atribuir automáticamente al estructurador el mismo fallo en la salida. Esta prueba no autoriza el paso a Puerta 2.
