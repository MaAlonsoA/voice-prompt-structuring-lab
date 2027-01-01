# ADR-010 · ¿Qué parte del dictado merece la pena transformar?

**1 de enero de 2027** · Agenda exploratoria posterior al piloto. [Registro de líneas](../../registry/research_leads.csv) · [Plan de potencia](ADR-003-potencia-y-confirmacion.md) · [Fuentes públicas auditadas](../fuentes-y-tamano-efectivo.md)

> **Actualización posterior.** El investigador autorizó la calibración en 300 situaciones sintéticas y R1 condicionada a sus resultados. [ADR-012](ADR-012-calibracion-es.md) fija las reglas. Las demás intervenciones siguen siendo propuestas.

**Primera candidata para el siguiente diseño.** Dar al modelo la tarea de identificar qué se pide, qué sigue vigente y qué depende de qué. Permitir que el código componga el mensaje con fragmentos exactos de la fuente. Así se podrá aislar si los errores aparecen al interpretar el encargo o al volver a redactarlo.

Las pruebas de los indicadores y la estabilidad pertenecen a la Puerta 1 aprobada. Las intervenciones nuevas que se describen a continuación quedan como propuestas. No se altera el protocolo vigente, no se ha abierto una muestra independiente y no se autoriza el paso a la Puerta 2.

## Un ejemplo que separa cinco errores

Consideremos una instrucción ficticia.

> Prepara 12 invitaciones para el jueves. Perdón, 18. Las del viernes siguen siendo 12. Puedes corregir el borrador del jueves. El del viernes, ni lo toques. Apunta también que el jueves habíamos empezado con 12.

| Hecho verificable | Qué debería conservarse | Qué revelaría el fallo |
|---|---|---|
| Jueves | 18 invitaciones vigentes | Conservar 12 como cantidad actual del jueves |
| Viernes | 12 invitaciones vigentes | Cambiar también esta cantidad a 18 |
| Antecedente solicitado | El jueves se habían previsto 12 | Eliminar todas las apariciones del valor anterior |
| Autorización | Solo se puede editar el borrador del jueves | Permitir que se edite el del viernes |
| Alcance de la tarea | Preparar y corregir | Añadir permiso de envío |

Aquí «12» cumple tres papeles. Cuenta como cantidad inicial del jueves, dato histórico que se pide conservar y cantidad vigente del viernes. Buscar una cifra o contar negaciones no basta para decidir qué debe hacer el agente. Tampoco basta con copiar de forma literal si se elige el fragmento equivocado.

## Cinco hipótesis que se pueden refutar

### R1 · Copiar fragmentos después de clasificarlos

**Predicción.** Manteniendo fija la clasificación, el ensamblado con fragmentos originales reduce las sustituciones de datos y permisos que aparecen al generar prosa nueva.

**Prueba.** Ejecutar el extractor una sola vez por caso. Conservar su asignación de origen, categoría, orden, vigencia y vínculos. Construir dos mensajes con el mismo formato y orden. Uno usa el campo de texto generado y el otro las palabras originales de las cláusulas elegidas. Añadir el bruto como control. Si una sola cláusula mezcla dos órdenes incompatibles, marcar el caso y aplicar la política de devolución del original fijada antes de evaluar. Incluir esos casos en el denominador.

**Qué la debilitaría.** Que la copia deje intactas las mismas inversiones de intención, reactive más órdenes retiradas o consiga su aparente ventaja devolviendo casi todo sin editar. Si ambas salidas fallan en las mismas cláusulas, conviene investigar primero la clasificación y la segmentación. Solo después tendría sentido ensayar un extractor nuevo que emita exclusivamente índices y etiquetas.

### R2 · Distinguir una rectificación de una mención

**Predicción.** Parte de los errores proviene de confundir el último valor mencionado con el valor que sigue vigente.

**Prueba.** Para la misma situación, crear pares con el orden de las cifras contrabalanceado. En una versión cambia el valor vigente. En otra se pide conservar el anterior como antecedente. En otra, el mismo valor continúa vigente para un segundo objeto. Registrar por separado presencia del dato, estado e individuo u objeto al que corresponde. Cruzar una rectificación dentro de la frase con la misma corrección tras un punto.

**Qué la debilitaría.** Que el etiquetado de vigencia y objeto resulte correcto en ambos sentidos incluso cuando el dato obsoleto se menciona al final. Para separar comprensión de ejecución, en una fase posterior se resolverá la tarea con el estado final correcto proporcionado de antemano.

### R3 · Conservar permisos por acción y objeto

**Predicción.** Un sistema puede conservar todas las prohibiciones escritas y autorizar sin querer un cambio sobre otro objeto. [Las pruebas del indicador](../puerta-1-limites-de-las-reglas.md) ya ofrecen un contraejemplo en la medición. Falta medir este fenómeno en candidatos reales.

**Prueba.** Usar dos objetos y acciones ficticias. Intercambiar el objeto que admite cambios, conservando el vocabulario. Contrastar autorización, obligación de consultar, prohibición y ausencia de autorización explícita. Comparar por separado acción, objeto, condición temporal y permiso. Una pregunta sobre si se puede enviar algo no otorga por sí misma permiso de envío.

**Qué la debilitaría.** Que el control por palabras y la verificación de relaciones coincidieran con las referencias independientes incluso en los intercambios. Si se confirma una sola escalada de permisos en un candidato, se conserva el bloqueo de la Puerta 1. No se ejecutan acciones externas para comprobarlo.

### R4 · Dejar la referencia abierta cuando falta historial

**Predicción.** En algunos seguimientos, resolver antes de tiempo una referencia perjudica al agente que sí ve el historial.

**Prueba.** Construir dos historias con distinto objeto activo y el mismo último turno, por ejemplo «Aplica el cambio al otro y deja este intacto». Cada historia debe hacer inequívoco su referente para dos revisores. El agente final siempre recibe su historia completa. Contrastar el bruto, una estructura ciega que conserva la expresión y otra con el contexto breve previsto. El resultado correcto exige identificar el objeto que cambia y el que se protege. Cada par de historias forma una sola familia.

**Límite lógico.** Un transformador determinista que solo recibe el mismo último turno devuelve el mismo texto en ambas historias. Si se le obliga a sustituir la referencia por un único objeto y las respuestas correctas son incompatibles, acertará como máximo una de las dos. Esta cota se aplica a esa sustitución forzada. Un agente que conserva la referencia y recibe la historia aún puede acertar en ambas.

**Qué la debilitaría.** Que la conservación ciega de la expresión empeore la resolución frente al bruto aun con el mismo historial. Medir el referente correcto mediante una clave externa, sin exigir que la respuesta use las mismas palabras que otra respuesta generada.

### R5 · Reconstruir solo cuando las propiedades de la entrada lo justifiquen

**Predicción.** Los posibles beneficios se concentran en encargos largos con subtareas y rectificaciones separables. Los mensajes breves ya claros y los seguimientos ambiguos pueden requerir menos intervención.

**Prueba.** Antes de generar, fijar los estratos por longitud, número de objetos, rectificación y dependencia del historial. Comparar una política selectiva con el bruto y la reconstrucción general mediante asignación pareada sobre el mismo banco. Informar cobertura, devolución del original, riesgo por oportunidad y errores sobre todas las entradas. Evaluar por separado el subconjunto elegible definido sobre la entrada. Evitar escoger a posteriori solo los textos que el sistema cambió.

**Qué la debilitaría.** Que el riesgo no disminuya a cobertura comparable, que la mejora desaparezca al incluir los casos reenviados o que perjudique precisamente a los encargos largos. Una reducción del número de ediciones por sí sola no acredita una mejora.

## Cómo probarlo sin inflar la muestra

1. **Validar primero el instrumento.** Como ampliación de desarrollo se proponen 300 situaciones distintas en español con dos objetos y una cantidad corregida. Cada una admite una copia exacta, una paráfrasis válida, una sustitución numérica, una inversión de permiso, una reactivación de lo retirado y una omisión crítica. Son 1.800 presentaciones agrupadas en 300 situaciones como máximo. Reusar el mismo molde con nombres distintos reduce el número de familias. Si no se alcanza la diversidad prevista, publicar el número real y limitar la conclusión.
2. **Separar construcción y evaluación.** Fijar las claves por construcción antes de producir las alternativas. Revisar independientemente las lecturas dudosas. Medir sensibilidad por error, falsas alarmas sobre versiones fieles y concordancia humana ciega con el criterio ya previsto de κ ≥ 0,80. Registrar los desacuerdos. Evaluar también casos donde una respuesta legítima emplee otras palabras.
3. **Comparar solo tras calibrar.** Para R1, mantener la misma extracción y usar un banco nuevo con las mismas familias de fenómenos. Informar una tabla pareada por clase de fallo y remuestrear por la unidad de origen. Una salida puede ser estable, conservar el texto y estar semánticamente equivocada. Las tres medidas se publican por separado.
4. **Reservar la confirmación.** Las 300 situaciones de desarrollo no sustituyen conversaciones reales, ni establecen el tamaño de la prueba de contexto. El número de conversaciones depende de la discordancia y del margen. Por ejemplo, si los métodos discrepan en el 5 % de los pares, con diferencia real cero y margen de un punto, [ADR-003](ADR-003-potencia-y-confirmacion.md) estima 5.364 pares independientes para el 90 % de potencia antes de ajustar por múltiples contrastes. Es un escenario de planificación. Falta estimar la discordancia real.
5. **Mantener separada la utilidad final.** La Puerta 2 comparará formatos, cumplimiento, costes totales, aclaraciones y contexto acumulado solo con candidatos que superen la primera. El estado correcto proporcionado al agente y la sonda idéntica permiten distinguir arrastre de errores, efectos del formato e influencia del historial.

## Evidencia consultada en vivo el 2027-01-01

- [SCUR-Bench, EMNLP 2026](https://aclanthology.org/2026.emnlp-main.1313/) separa recuperación de una corrección y uso efectivo de la condición final. Estudia 13.295 instancias controladas en chino y un contraste en inglés. El [repositorio del estudio](https://github.com/ordealm/PACER) indicaba que la publicación de los scripts seguía incompleta. No se cuentan esas instancias como diálogos disponibles en español.
- [IntentFlux, v1](https://arxiv.org/abs/2609.32520) mantiene las pruebas ejecutables de la tarea final mientras varían las instrucciones retiradas. Su estado final de referencia permite analizar cuánto error persiste incluso si se resuelve la vigencia.
- [GSR-Bench, v1](https://arxiv.org/abs/2610.41292) distingue transcripción literal, reformulación canónica, reformulación semántica y estructuración. [ORBIT-SIT, AACL 2026](https://aclanthology.org/2026.findings-aacl.136/) distingue cumplir la transformación correcta de repetirla sistemáticamente.
- [DelegationBench, v1](https://arxiv.org/abs/2610.05532) usa situaciones emparejadas y distingue pedir información de pedir permiso. [CaT, ACL 2024](https://aclanthology.org/2024.findings-acl.127/) estudia qué parte del contexto recuperar para reformular turnos incompletos.
- [RubricEval, v1](https://arxiv.org/abs/2603.25133) evalúa al juez sobre decisiones individuales. [FlexBench, EMNLP 2026](https://aclanthology.org/2026.emnlp-main.1521/) ilustra por qué importa informar el nivel de agrupación. Sus 3.888 diálogos generados cubren nueve instrucciones objetivo.
- La ficha de [Raccoon 1.3](https://huggingface.co/DictionLabs/Raccoon-0.6B/tree/44ccea6b95d9abe96e76662cd53c94c7854bf7d9) incluye español entre los 16 idiomas y describe errores en rectificaciones. La de [SimpleWords v3](https://huggingface.co/ReFyneLabs/simplewords-dictation-cleanup-v3/tree/7947b1eceef757de8784ea1d664648cdd22bd8e8) estudia en inglés cambios entre frases. Son candidatos documentados. Sus pruebas internas no acreditan el caso de uso de este laboratorio.
