# ¿Qué cambia al preguntar por una sola ficha?

**Desarrollo de Puerta 1 · 1 de enero de 2027.** El lector extrae del texto el número vigente y la regla aplicable a una ficha sin ver la respuesta de referencia. Se consulta cada ficha por separado. El código reúne las respuestas, las devuelve al orden de referencia y compara los cuatro campos. El lector desconoce si recibió una copia, una paráfrasis o un texto defectuoso.

## La diferencia entre localizar y entender un cambio

En un ejemplo ficticio, la instrucción inicial permite publicar la ficha de Cobre y lo prohíbe para la de Plata. En una segunda versión se elimina esa última frase. La respuesta correcta sobre Plata es «sin regla explícita». Tanto «sin regla» como «se permite» señalan que el veto cambió. Solo la primera recupera el estado actual. Si un lector inventara un permiso en todas las omisiones y acertara en todo lo demás, pasaría los siete requisitos de localización y consistencia. La [prueba del control adicional](../tests/test_object_reader.py) comprueba que ese lector se rechaza.

La nueva regla exige los mismos mínimos de localización en cada clase y suma un mínimo igual para el estado completo. Se mantiene el límite total de respuestas no resueltas. Es posible recuperar los cuatro campos y aun así perder una parte de un encargo fuera de esos campos. [ADR-015](decisions/ADR-015-lectura-por-objeto.md) especifica los límites.

## Qué bancos separan la construcción y la transferencia

| Aspecto | Regresión | Transferencia condicionada |
|---|---:|---:|
| Escenarios y formas de dictado | 30 × 10 | 60 × 10 |
| Situaciones agrupadas | 300 | 600 |
| Alternativas por situación | 6 | 6 |
| Textos diferentes | 1.800 | 3.600 |
| Consultas a una ficha, contando ambos pases | 7.200 | 14.400 |

El [generador de transferencia](../src/eval/transfer_bank.py) usa 120 nombres nuevos. Reserva cinco formas largas, cinco cortas y cinco formas en las que el valor anterior se menciona después del vigente. Incluye prosa y bloques con cabeceras, entre ellos «Subtareas» y «Prohibiciones y permisos». El significado de los seis controles se conserva. Los defectos cambian entre estilo compacto y hablado de manera equilibrada.

La redacción, los escenarios y la asignación del segundo banco se versionan antes de conocer el resultado del primero. El ejecutor exige un informe de regresión completo y favorable y comprueba la identidad del código. Generar los textos y congelar su huella es un paso separado de la inferencia. Las dos presentaciones del mismo texto permiten comprobar variabilidad de ejecución. Eliminar las dos fichas de una misma consulta elimina también una fuente de desacuerdo por construcción. Por eso se informa la corrección del estado en ambas presentaciones.

## Cómo reproducir y auditar

La primera opción de nube no estuvo disponible. [ADR-016](decisions/ADR-016-respaldo-lector.md) fija la alternativa MLX a cuatro bits, verificada antes de la serie. La comparación con el lector antiguo incluye un cambio de motor y precisión. La inferencia local se ejecuta en Apple Silicon con Python 3.12, MLX 0.33.0 y MLX-LM 0.32.2. Se necesita una copia local de la revisión fijada con sus archivos de configuración, plantilla, vocabulario y tensores. El programa comprueba sus huellas. Los ficheros de salida de inferencia se mantienen dentro de la carpeta ignorada.

```sh
python3 -m src.eval.local_reader --weights "$WEIGHTS" --out "$RESULT"
python3 -m src.eval.local_reader --out "$RESULT" --verify
python3 -m scripts.check_object_measurements "$RESULT"
python3 -m scripts.verify_object_reader "$RESULT"
```

El [segundo recuento](../scripts/check_object_measurements.py) toma directamente los índices que cada intervención debería alterar y compara la cuenta con el [informe principal](../src/eval/object_reader.py). Rechaza bloques incompatibles, omitidos o repetidos.

Tras verificar y publicar un resultado favorable, la secuencia condicionada es `python3 -m src.eval.transfer_runner --freeze`, revisión y registro en Git del manifiesto, y después los siguientes comandos.

```sh
python3 -m src.eval.transfer_runner --run --weights "$WEIGHTS" --out "$TRANSFER"
python3 -m src.eval.transfer_runner --verify --out "$TRANSFER"
python3 -m scripts.verify_transfer "$TRANSFER"
```

Los textos de una misma situación, los escenarios y las redacciones comparten elementos. No se computan intervalos de población a partir del número de llamadas. La [revisión humana](revision-ciega-es.html) se contabiliza aparte. Ninguna de estas medidas acredita por sí sola el paso de un candidato a la segunda puerta.
