# ADR-018 · Una sola intervención por cuenta en la selección de contexto

**1 de enero de 2027 · Inventario exploratorio tras [EXP-P39](../fuentes-y-tamano-efectivo.md).** La prioridad voraz de ADR-017 dejaba hasta 190 ternas con un autor compartido. Se fija un segundo inventario antes de resolver la selección. No se consultan candidatos ni resultados de evaluación. Se conserva el inventario original completo.

## Dos universos sin sumar sus resultados

Usar las mismas preguntas de extensión acotada y todas las opciones elegibles de cada pregunta, sin imponer la selección voraz. (A) Permitir dos respuestas válidas. (B) Exigir además que al menos una respuesta elegida tenga un seguimiento admisible. El autor del seguimiento no aporta texto al conjunto seleccionado y no entra en el cómputo de contribuyentes. No presentar el subconjunto B como una muestra adicional independiente.

## Problema discreto

Crear una variable binaria por pregunta y otra por cada respuesta de su árbol. Maximizar el número de preguntas aceptadas con estas restricciones.

- Para cada pregunta, la suma de las respuestas elegidas debe ser exactamente dos veces su indicador. En B, la suma de las respuestas con seguimiento debe ser al menos su indicador.
- Cada identificador de autor conocido y cada texto normalizado se pueden usar como máximo una vez en la muestra entera, sea cual sea el papel. Excluir mensajes sin identificador de autor.
- Recorrer los árboles y las alternativas por prioridad fija. Usar SciPy 1.18.1 con NumPy 2.6.0, un hilo, brecha relativa objetivo cero, límite de 600 segundos por universo. Si se agota, publicar el número efectivamente alcanzado y la cota superior del motor. No llamar máximo a una solución sin certificar. No repetir para elegir subconjuntos favorables.
- Verificar por separado los papeles, los vínculos padre-hijo, las longitudes, los autores, las repeticiones de texto y los controles de seguimiento. Conservar el listado ordenado de índices solo localmente. Publicar las cantidades verificadas y la huella conjunta de la selección de índices para distinguir empates de optimización. Nunca publicar huellas de mensajes o cuentas individuales.

Aunque no se repitan cuentas, puede haber personas con varias cuentas, temas relacionados o consignas comunes. Los tamaños resultantes sirven para dimensionar el estrato de conversación pública escrita. No aplicarlos a mensajes de voz ni afirmar que bastan para probar un margen de un punto porcentual.
