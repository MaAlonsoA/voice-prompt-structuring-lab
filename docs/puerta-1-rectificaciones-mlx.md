# ¿Corregir una cifra equivale a borrar la anterior?

**EXP-P29 · 1 de enero de 2027 · Prueba funcional de Puerta 1**
[Diseño previo](decisions/ADR-009-muesli-es-en.md) · [Código ejecutado](../src/eval/cleanup_smoke.py) · [Resultados agregados](../registry/gate1_cleanup_smoke.json)

**Las dos versiones de Muesli reprodujeron la secuencia de cifras esperada en las cuatro formas de una instrucción sencilla.** El resultado justifica conservar los dos casos de uso en las pruebas posteriores. En dictados largos sigue pendiente comprobar si el sistema asigna cada cantidad al objeto adecuado y mantiene su vigencia.

## Un ejemplo ficticio del contraste

| Entrada abreviada | Secuencia de cifras esperada |
|---|---|
| Prepara 46 cajas y 74 sobres. | 46, 74 |
| Prepara 17 cajas, no, espera, prepara 46 cajas y 74 sobres. | 46, 74 |
| Prepara 17 cajas. No, espera, prepara 46 cajas y 74 sobres. | 46, 74 |
| Prepara 46 cajas y 74 sobres. Anota también que antes eran 17 cajas. | 46, 74, 17 |

La cuarta forma contiene una instrucción limpia para conservar la historia. En las formas segunda y tercera se repiten el verbo y los objetos al rectificar. La prueba deja fuera las rectificaciones elípticas, las referencias al turno anterior y los casos donde un mismo número tiene varias funciones.

## Qué ocurrió

Cada celda cuenta los estímulos que reprodujeron **exactamente los enteros previstos, en orden, en las dos ejecuciones**. El denominador de 24 combina 12 situaciones con el intercambio de las cantidades inicial y definitiva. Se utilizó una sola plantilla por idioma.

| Versión e idioma | Limpio | Corrección tras coma | Corrección tras punto | Mención histórica |
|---|---:|---:|---:|---:|
| v15 · español | 24/24 | 24/24 | 24/24 | 24/24 |
| v16 · español | 24/24 | 24/24 | 24/24 | 24/24 |
| v15 · inglés | 24/24 | 24/24 | 24/24 | 24/24 |
| v16 · inglés | 24/24 | 24/24 | 24/24 | 24/24 |

Los 192 estímulos, dos versiones y dos órdenes produjeron 768 generaciones. En cada versión las dos ejecuciones de cada estímulo coincidieron literalmente. Los controles limpios y las menciones históricas se devolvieron intactos. Las dos formas de rectificación cambiaron y conservaron ambas cifras vigentes en la posición prevista. Ninguna salida quedó vacía o alcanzó el tope de 1.024 tokens. No hubo discrepancias en las tablas pareadas de secuencias numéricas.

El criterio de cifras dejaría pasar una respuesta que cambiase «cajas» por «sobres» manteniendo el orden de los números. También podría penalizar una corrección válida que expresa una cantidad con letras. **No se ha medido la fidelidad completa ni se han observado 768 conversaciones independientes.** La igualdad en una sola plantilla impide decidir qué versión funciona mejor en general. Los recuentos se mantienen separados del [piloto con dictados heterogéneos](puerta-1-piloto-v2.md).

## Coste observado en los tokenizadores de entrada

| Texto sin la plantilla del chat, 96 entradas por idioma | v15 | v16 | Diferencia respecto a v15 |
|---|---:|---:|---:|
| Español | 2.094 | 2.440 | +16,52 % |
| Inglés | 1.868 | 1.876 | +0,43 % |

Ambos tokenizadores recuperaron los 192 textos originales sin pérdida. La v16 necesitó 346 tokens más en el conjunto español y ocho más en el inglés. Son tokens de entrada del limpiador para estas frases concretas. El coste del agente, su razonamiento y los turnos posteriores quedan fuera de esta prueba. Las fichas de ambos modelos anuncian inglés y hay cambios simultáneos de pesos y vocabulario entre versiones.

## Reproducción

La primera ejecución, EXP-P28, se detuvo antes de generar al detectar que el fin del documento y el fin del turno diferían. EXP-P29 comprobó ambos identificadores por separado y detuvo la generación en el fin de turno. Se usaron MLX 0.33.0 y MLX LM 0.32.2, pesos de ocho bits verificados contra las huellas almacenadas en el programa, decodificación voraz y orden equilibrado AB/BA con semilla 42. Las entradas son enteramente sintéticas.

Con los dos directorios de pesos indicados por las variables de entorno, una ruta de salida nueva y las revisiones fijadas en el diseño, se puede repetir la ejecución y comprobar el informe.

```sh
uv run --no-project --python 3.12 --with 'mlx-lm==0.32.2' --with 'mlx==0.33.0' --with 'pydantic>=2,<3' \
  python -m src.eval.cleanup_smoke --v15 "$V15" --v16 "$V16" --out "$OUT"
python3 -m scripts.verify_gate1_reports smoke "$OUT"
python3 -m scripts.verify_gate1_reports smoke registry/gate1_cleanup_smoke.json
```
