# ADR-004 · Verificación del tokenizador antes de puntuar

**2027-01-01 · Corrección de implementación en Puerta 1.** Se tomó la decisión antes de obtener las primeras tablas comparativas. Los textos, el modelo, la regla de decisión y los umbrales permanecen iguales.

## Incidencia reproducida

Con Transformers 5.27.1 y Tokenizers 0.23.3, el cargador automático del verificador en esta sesión partió «Yes» en tres tokens y «No» en dos. También codificó en 30 tokens una oración de control que los archivos del modelo codifican en siete. Clasificar solo el primer token en esa situación mide preferencias por letras. Se interrumpió el intento y se descartaron sus puntuaciones parciales.

Se verificó en el nodo la [revisión del modelo](https://huggingface.co/bespokelabs/Bespoke-MiniCheck-7B/tree/1ed7786bcda3fa1dc35f7c4ed9e3f36b785d33b8) consultada el 2027-01-01. Los archivos oficiales de SentencePiece y Tokenizers dieron el mismo resultado en ocho variantes de etiqueta y dos frases sintéticas. La [plantilla del modelo](https://huggingface.co/bespokelabs/Bespoke-MiniCheck-7B/blob/main/tokenizer_config.json) ya incorpora la marca de inicio de secuencia. Hay que evitar que se añada por duplicado.

Al comparar seis cadenas fijas con la lectura directa del archivo de tokenización, se reprodujo el fallo en seis de seis con el evaluador. En el mismo control hubo coincidencia en las seis con cada uno de los otros cinco cargadores de Transformers del piloto. La variante GGUF usa otro motor y queda fuera de esta comprobación.

## Corrección y alcance

- [Cargar el archivo de tokenización original](../../src/eval/minicheck_tokens.py) verificando su revisión y huella. Comprobar los ocho identificadores de etiqueta y la frase de control antes de puntuar.
- Comprobar el principio y el final de la plantilla en cada entrada. Detener la ejecución ante una plantilla truncada.
- Exigir una clasificación positiva para un hecho idéntico y negativa para una contradicción simple. Ambos controles se hacen con frases sintéticas ajenas al banco. Se conserva el corte previo de 0,5.
- Recalcular todas las condiciones a partir de las salidas congeladas y verificadas. No reutilizar ninguna puntuación anterior.

Son pruebas de funcionamiento del programa. La calibración en dictados españoles, las referencias independientes y la evaluación de la intención siguen pendientes.

## Comprobación de las posiciones en la secuencia

Una vez corregidos los tokens, el evaluador asignó la misma etiqueta al hecho y a su contrario. Se detuvo antes de leer los casos para puntuación. Un diagnóstico con cuatro enunciados sintéticos encontró valores iniciales nulos en los vectores de frecuencia de las cinco primeras capas inspeccionadas. La [implementación publicada](https://huggingface.co/bespokelabs/Bespoke-MiniCheck-7B/blob/1ed7786bcda3fa1dc35f7c4ed9e3f36b785d33b8/modeling_internlm2.py) inicializa estos vectores en el constructor y los excluye del archivo de pesos. La [configuración oficial](https://huggingface.co/bespokelabs/Bespoke-MiniCheck-7B/blob/main/config.json) fija la base en un millón. Consulta del 2027-01-01.

Se fijó la revisión del modelo, se compararon las frecuencias de **cada capa** con su valor teórico y se añadió una llamada al inicializador del propio modelo cuando no coinciden. Se comprueba de nuevo el resultado y se detiene el proceso ante incompatibilidades o salidas numéricas no finitas. No se altera ningún peso entrenado. Se mantienen los mismos controles sintéticos.
