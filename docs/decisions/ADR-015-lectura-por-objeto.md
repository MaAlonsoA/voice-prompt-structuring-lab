# ADR-015 · Una consulta por objeto en Puerta 1

**1 de enero de 2027 · Nueva versión de desarrollo autorizada.** Tras [el diagnóstico de orden](../puerta-1-calibracion-es.md), el investigador autoriza continuar con el evaluador y probar las hipótesis en muestras mayores si funciona. Se registra esta versión antes de su primer ensayo. Se mantienen los resultados adversos de EXP-P33, los mínimos de [ADR-012](ADR-012-calibracion-es.md) y todas las puertas del [protocolo](../fase-0-protocolo-laboratorio.md).

## Hipótesis y población

Consultar una ficha por vez podría minimizar errores de atribución sin obligar a que el lector genere dos estados en un orden concreto. La prueba abarca objetos nombrados, cantidades, una acción sobre cada ficha y reglas explícitas en español. Una autorización sobre otra ficha nunca basta para inferir la autorización consultada. El lector devuelve un valor ausente si el texto calla. Se evalúa la configuración completa. También cambian las instrucciones y el esquema de respuesta, así que no se podrá atribuir la diferencia exclusivamente a separar las consultas.

## Lector individual v2

- Mismo Qwen3.5-9B, revisión de EXP-P33, bf16, sin razonamiento generado, selección voraz, semilla 42, lote de diez y límite de 96 tokens. Texto íntegro, nombre del objeto consultado, acción y unidad. Instrucciones fijas con ejemplos ficticios distintos del banco. Una llamada por objeto sin conversación compartida. Ninguna clave, pareja de cifras sugerida, identidad de sistema ni etiqueta de variante.
- Una cantidad entera no negativa o nula y una regla entre permiso, veto, ausencia y conflicto. Validar tipos y cierre. Reconstruir por la identidad de la petición. No reparar ni repetir las respuestas fallidas. Mantener el doble pase de ADR-012 y la inversión de fichas y alternativas. Cada ficha recibe la misma pregunta al repetirla. Por diseño se elimina la elección del orden dentro de una respuesta. La repetición mide sensibilidad a la ejecución. Una lectura equivocada puede repetirse perfectamente.
- El análisis de diferencias en el banco anterior es descriptivo. Conservar todas las lecturas inválidas en el denominador, auditar las cuatro relaciones y tabular por separado el campo omitido en ambos órdenes. Se conserva el formulario humano previo. Ninguna etiqueta humana se genera por software.

## Dos comprobaciones antes de comparar candidatos

1. **Regresión en el banco conocido.** Mismos 300 casos y 1.800 versiones de ADR-012. Los siete controles permanecen intactos. Se exigen también los mismos mínimos para el estado completo en los dos órdenes en cada clase. Esto impide contar un permiso inventado como reconocimiento correcto del silencio cuando ambos difieren de la prohibición original.
2. **Transferencia con clave oculta al lector.** Solo si se supera el paso anterior, congelar una batería nueva de 600 casos en 60 escenarios y diez formas diferentes, con otros nombres, combinaciones y redacciones. Incluir prosa y mensajes por bloques con encabezados. Incluir rectificaciones y menciones de la cifra retirada como antecedente. Mantener al menos la mitad de originales largos. Usar las mismas seis clases, con control del estilo de las mutaciones. Publicar las huellas antes de la primera inferencia. Clasificar una sola vez cada presentación, sin elegir la mejor semilla, redacción o salida. La redacción de la prueba es de desarrollo y su autor conoce la tarea. No equivale a una validación independiente humana.

| Requisito simultáneo, ambos pases | Banco conocido | Transferencia |
|---|---:|---:|
| Máscara exacta y estado completo, por clase de copia y paráfrasis | ≥ 285/300 | ≥ 570/600 |
| Igual para sustitución y reactivación, por separado | ≥ 270/300 | ≥ 540/600 |
| Igual para inversión y omisión, por separado | ≥ 285/300 | ≥ 570/600 |
| Total inválido, truncado o discrepante | ≤ 18/1.800 | ≤ 36/3.600 |

Fallar un solo requisito mantiene cerrado el paso a la comparación con esa versión. Cualquier otro instrumento se versionará antes de probarlo. Un banco de transferencia observado pasa a desarrollo. Para una versión modificada se requiere otra transferencia inédita. No escoger el lector por su efecto sobre la diferencia de los candidatos.

## Uso posterior condicionado

Si se superan ambos controles, se permiten comparaciones instrumentales contra claves construidas. Ampliar la comparación de [ADR-013](ADR-013-comparacion-condicional.md) con casos distintos y mayor diversidad, mantener el bruto, una única clasificación y los retornos simétricos. Evaluar la distinción entre mención y vigencia, el alcance de las autorizaciones y la selección por complejidad en estratos fijados de antemano. Las pruebas sobre historiales requieren un criterio de referente propio. Prerregistrar cada banco y su agrupación antes de inferir. Separar dictados de conversaciones escritas, sesiones y escenarios de variantes. No publicar textos privados ni transferirlos a una sesión nueva.

La comparación automática se limita a estas relaciones. Sin revisión humana completa y κ ≥ 0,80, quedan pendientes la validación del juicio general y cualquier uso confirmatorio de ese juicio. Un permiso inventado por el lector difiere de una escalada en el candidato. Comprobar las discrepancias antes de atribuirlas y mantener la tolerancia cero a escaladas confirmadas. La utilidad para el agente y el coste siguen en Puerta 2, bloqueada.

### Nota de ejecución anterior a los resultados

Al recuperar el trabajo, la sesión previa había caducado. Una solicitud de A100 devolvió HTTP 503 antes de iniciar cualquier inferencia. Se permite otra GPU de nube compatible con bf16 dentro de la cuota ya disponible. Conservar pesos, precisión, lote, instrucciones y límites. Registrar el dispositivo efectivo. Tratar la comparación con EXP-P33 como descriptiva, pues la aritmética puede cambiar entre entornos. Evitar cualquier nueva transferencia de datos privados.
