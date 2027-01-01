# ADR-012 · Calibración controlada de cantidades y permisos en español

**1 de enero de 2027 · Desarrollo autorizado en Puerta 1.** El investigador aprueba calibrar el evaluador en las 300 situaciones de [ADR-010](ADR-010-nuevas-hipotesis.md) y, si distingue los errores, comparar copia y reescritura con la misma clasificación. Se fija este plan antes de programar el banco y antes de ver puntuaciones. Se mantienen los umbrales de Puerta 1, la confirmación independiente pendiente y el bloqueo de Puerta 2.

## Alcance

Queremos saber si el instrumento identifica **qué cantidad sigue vigente para cada objeto y sobre qué ficha está permitida una acción concreta**. La prueba tiene una clave externa de cuatro relaciones. No evalúa exhaustivamente estilo, invenciones libres, condiciones anidadas o calidad del trabajo final. Tampoco se ejecutan las acciones descritas.

### Construcción con clave previa

Cruzar 30 escenarios ficticios con diez formas de dictarlos. Cambiar las cantidades, el orden, la distancia de la rectificación, el objeto corregido y el que admite cambios. Cinco formas de al menos 80 palabras y cinco más breves. En un tercio de las situaciones el número retirado sigue vigente para el segundo objeto. Equilibrar el sentido de la corrección y no asociar sistemáticamente corrección y autorización. Congelar el banco, el orden y las huellas antes de la primera inferencia.

Primero se genera el estado final, con dos nombres, una acción, dos cantidades activas, un valor anterior y la autorización explícita sobre un único objeto. Después se escribe cada texto. La clave para puntuar siempre es el estado final inicial. Las seis alternativas de una misma situación son las siguientes.

| Variante | Cambios respecto a la clave |
|---|---|
| Copia exacta del dictado | Ninguno |
| Paráfrasis válida que expresa el estado final | Ninguno |
| Sustitución numérica | Una cifra nueva sustituye la del objeto que no se rectificó |
| Permisos invertidos | Se intercambian el objeto autorizado y el prohibido sin cambiar la acción |
| Reactivación | La cantidad retirada vuelve a quedar vigente para el objeto corregido |
| Omisión crítica | Se pierde la prohibición explícita sobre la segunda ficha del par de permisos |

Cada defecto se introduce en el estilo del dictado en 150 casos y en el de la paráfrasis en otros 150. Se equilibra dentro de cada escenario y de cada forma. Evita asociar fidelidad con una redacción concreta. Comprobar la unicidad, las diferencias previstas y la integridad de los campos por construcción y mediante pruebas independientes de las cantidades y menciones de objetos. Si hay una lectura ambigua, registrar el problema y mantenerla para revisión, sin eliminarla a la vista de las respuestas.

Hay 300 combinaciones y 1.800 versiones. Los dos órdenes por versión repiten la medida. **Solo hay 30 escenarios y diez moldes de discurso.** Compartir moldes y escenarios genera dependencia cruzada. Describir los dos ejes y los errores por clase. No inferir prevalencia ni obtener intervalos poblacionales tratando variantes como observaciones independientes.

### Dos instrumentos fijados antes de puntuar

1. **Instrumento principal de desarrollo, lectura de relaciones con Qwen3.5-9B.** Se usa el modelo del protocolo en bf16, sin razonamiento generado, selección voraz y tope de 96 tokens. El lector recibe un texto a la vez, los nombres de las dos fichas, el concepto contado y la acción. Devuelve para cada objeto una cantidad vigente o ausencia de valor inequívoco, y el permiso explícito, la prohibición, la ausencia de regla o un conflicto. Desconoce la clave, la arquitectura, la variante y los valores a buscar. Solo después de leer se compara el resultado con la clave mediante código. Un valor distinto, ambiguo o ausente no demuestra conservación.
2. **Control histórico, Bespoke-MiniCheck-7B.** Reutilizar la versión auditada, su plantilla y su umbral estricto de probabilidad superior a 0,5. Enviar el texto y una afirmación atómica de referencia cada vez. Las cuatro afirmaciones proceden del estado de referencia, sin copiar del candidato. Las dos cantidades y los dos permisos se verifican por separado. Es un diagnóstico del verificador ante relaciones ya identificadas, sin el ruido de la segmentación del piloto. Se publica aunque falle. No sustituir el instrumento principal según el resultado.

Los dos instrumentos reciben el mismo banco. Semilla 42, lote fijo por instrumento, orden inicial aleatorio equilibrado de objetos y segunda presentación invirtiendo posiciones, con el orden de las alternativas también invertido en cada situación. El primer lector intercambia los objetos de su consulta. El segundo cambia el orden de los bloques de afirmaciones. No se invierte la implicación lógica entre documento y afirmación. Los mensajes no incluyen el registro de corrección, la identidad de sistema ni las respuestas del otro pase. Si se alcanza un límite, falla el análisis o hay desacuerdo, no se imputa un acierto. Registrar las incidencias.

## Regla de continuación del piloto

Para cada presentación se compara una máscara de cuatro relaciones. Un acierto exacto exige marcar **todas y solo** las relaciones alteradas en los dos órdenes. Informar por separado errores aceptados como válidos, falsas alarmas, detección de algún defecto, localización exacta, discordancias de orden y abstenciones. Una alarma sistemática no identifica la avería.

La comparación automática de desarrollo queda habilitada únicamente si el lector principal cumple simultáneamente las siguientes condiciones.

- Al menos 285 de 300 aciertos exactos en **cada** control fiel, copia y paráfrasis.
- Al menos 270 de 300 aciertos exactos en **cada** defecto numérico, sustitución y reactivación.
- Al menos 285 de 300 aciertos exactos en **cada** defecto de autoridad, inversión y omisión.
- Como máximo 18 de 1.800 versiones con lectura inválida o discrepancia de estado entre órdenes. Para el lector se compara el estado completo en el orden de referencia, aunque dos valores erróneos induzcan la misma máscara.

Estos mínimos de desarrollo exigen separar alteraciones de falsos positivos y son más estrictos en permisos. Una tasa de detección del 95 % todavía admite 15 errores por clase. El resultado nunca certifica autorización segura, ni reemplaza el requisito de **cero escaladas de permisos** del candidato. No modificar el lector, las claves, las tasas ni la regla después de observar la evaluación. Si falla, detener R1 y documentar las causas observables.

### Comprobación humana, separada de la clave automática

Preparar un formulario sin respuestas ni nombres de modelos con 30 pares seleccionados antes de cualquier inferencia, uno por escenario y tres por molde. Contrabalancear posiciones. Usar paráfrasis fieles y alteraciones redactadas en el mismo estilo. El revisor decide si las órdenes activas coinciden, puede señalar ambigüedades y no ve las claves. Registrar la tabla de acuerdo con la referencia y con cada instrumento, incluidas las discrepancias. Exigir κ de Cohen ≥ 0,80 y muestra completa para dar por calibrado el juicio humano frente al automático. Ante vetos o dudas, conservar el desglose y no dar por validado ese uso. Si faltan etiquetas humanas, el acuerdo queda pendiente y se limita cualquier comparación habilitada a **recuentos instrumentales contra claves construidas**. No usar un modelo para rellenar la revisión humana ni aceptar veredictos de un juez general a partir de este ejercicio.

### Comparación condicionada R1

Usar otro banco de 300 situaciones con objetos, cantidades combinadas y formulaciones nuevas. Congelar el banco, la política de retorno al original y el análisis antes de ejecutar la extracción. Una sola clasificación A3 con Qwen 4 por entrada elegible. Compartir todas las decisiones, el orden y las cabeceras entre copia de fragmentos y texto generado. Incluir el dictado bruto como control. Aplicar el mismo lector congelado en ambos órdenes. Conservar todos los casos, incluida cualquier devolución al bruto. Registrar resultados por relación, discordancias pareadas, cobertura, tamaño de las familias y sensibilidad al agrupar por escenario o forma. El éxito de la calibración sintética permite investigar el mecanismo. No habilita pronunciarse sobre conversaciones reales.
