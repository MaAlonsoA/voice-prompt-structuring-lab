# ADR-016 · Calibración local si falta el nodo de nube

**1 de enero de 2027 · Contingencia de desarrollo de Puerta 1.** Al solicitar una instancia, Colab devolvió HTTP 503 para A100, L4 y H100. Las solicitudes fallidas de infraestructura preceden a la carga de pesos y no producen observaciones. No se mueve ningún dato privado.

## Versión y decisión previa

Se dispone de un respaldo con [Qwen3.5-9B cuantizado a cuatro bits para MLX](https://huggingface.co/mlx-community/Qwen3.5-9B-4bit/tree/8b2b98c00a6b4d291155e4890773ca8f769aee53), verificado en vivo el 1 de enero de 2027. La [ficha de la conversión](https://huggingface.co/mlx-community/Qwen3.5-9B-4bit/blob/8b2b98c00a6b4d291155e4890773ca8f769aee53/README.md) indica como origen Qwen3.5-9B. No se presupone que los pesos cuantizados reproduzcan las lecturas en bf16.

Si la nube sigue sin estar disponible al iniciar el banco, usar la versión local **v2m**. El primer entorno que complete los controles técnicos y empiece la calibración será el primario de esta serie. Registrar también cualquier aborto. Si vuelve la nube, mantener la versión iniciada y sus criterios. Una réplica en distinta precisión constituye otra serie. No intercambiar lectores sobre las salidas de los candidatos.

## Protocolo

- Conservar exactamente las instrucciones, ejemplos, clave oculta, orden de peticiones, dos lecturas independientes y regla doble de [ADR-015](ADR-015-lectura-por-objeto.md). No reutilizar respuestas, selecciones ni estado de otros mensajes. Lotes de diez consultas, semilla 42, selección voraz, sin razonamiento generado, máximo 96 tokens. Las respuestas inconclusas cuentan como tales.
- MLX 0.33.0 y MLX-LM 0.32.2. Validar pesos, plantilla, vocabulario y configuración por huella. Reusar únicamente el prefijo constante anterior a los datos del usuario con una copia de caché por consulta. Si el motor no soporta el prefijo, procesar íntegramente los mensajes en un reinicio documentado. Antes del banco, verificar parseo, aislamiento y equivalencia con y sin prefijo en ejemplos técnicos externos a los bancos. No elegir una modalidad según aciertos en la calibración.
- Si se interrumpe el proceso, reanudar solo bloques completos emparejados por huella de modelo, revisión, código, diseño y plan de asignación. Conservar cualquier fichero intermedio en almacenamiento local ignorado. Exportar solo agregados. Comprobar el resultado con una segunda pasada de contabilidad, sin repetir inferencias.
- Mantener la transferencia en 600 situaciones nuevas, los siete criterios originales y los seis de estado, también en caso de cuantización. Esta prueba evalúa un lector especializado. El resultado no certifica que cualquier instrucción se pueda resumir con cuatro campos.
