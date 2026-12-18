# Conversar con Mark en tu propio equipo

Instala y abre [Ollama](https://ollama.com/download). En Mark, descarga un modelo y espera a que termine la verificación. Si ya tienes modelos de conversación en `ollama list`, puedes elegir uno de ellos. La primera respuesta puede tardar mientras se carga en memoria.

| Modelo | Descarga aproximada | Cuándo elegirlo |
| --- | --- | --- |
| [qwen2.5:0.5b](https://ollama.com/library/qwen2.5:0.5b) | 400 MB | Para probar texto en equipos modestos. Puede fallar en preguntas complejas. |
| [qwen3:4b](https://ollama.com/library/qwen3:4b) | 2,5 GB | Para conversar, redactar y programar con más contexto. |
| [qwen3-vl:2b](https://ollama.com/library/qwen3-vl:2b) | 1,9 GB | Para conversar sobre una imagen o captura que tú compartes. |

Las cifras son orientativas y cambian al actualizarse los modelos. La ejecución necesita RAM adicional. Para probar otras familias compatibles, descarga el modelo local desde Ollama, por ejemplo con `ollama pull deepseek-r1:1.5b`, y vuelve a abrir Mark. Revisa las condiciones de uso de cada modelo.

El modo automático prioriza Qwen 3 de 4B, otros Qwen 3 y luego DeepSeek, Qwen, Gemma y Llama. Con una imagen busca un modelo que anuncie capacidad de visión. Si el agente visual usa un modelo sin esa capacidad, asígnale uno con visión o restablece la selección automática.

## Cómo delegar

Mark detecta temas por palabras clave y consulta hasta dos especialistas automáticamente. Puedes indicarle a quién llamar con una mención.

| Prueba este mensaje | Qué hace |
| --- | --- |
| `@Ada revisa esta función de Python y sugiere pruebas` | Ayuda con código y seguridad defensiva. |
| `@Vega estima el punto de equilibrio de mi tienda` | Examina estrategia, costes y riesgos. |
| `@Luna redacta un guion de 30 segundos para un reel` | Propone contenido creativo. |
| `@Bruno cuestiona los supuestos de mi plan` | Busca fallos y alternativas. |
| `¿Qué ves en esta captura?` con una imagen | Iris la analiza antes de que Mark responda. |
| `@equipo revisen esta propuesta` | Consulta a Ada, Vega, Luna y Bruno, en ese orden. |
| `@Mark explica la idea en una frase` | Evita la delegación automática por tema. |

Cada especialista hace **una llamada independiente a su modelo asignado** con instrucciones de trabajo propias. Mark recibe sus aportes y redacta la respuesta final. El equipo completo puede tardar mucho más que Mark solo. Las respuestas del modelo se tratan como texto. Un modelo puede equivocarse, incluso al describir una captura o interpretar números. Verifica datos y recomendaciones importantes antes de actuar.

Dile **«Enséñale a Ada que prefiero pruebas con unittest»** y luego **«@Ada propón pruebas para esta función»**. Las preferencias se guardan en [la memoria Markdown](MEMORY.md) y se recuperan como contexto. Esto personaliza las respuestas y mantiene intactos los pesos del modelo. Las preferencias de un agente pueden verse reflejadas en su aporte al equipo. Evita incluir secretos en las notas, conversaciones y capturas.

## Coste, privacidad y límites

- La descarga necesita internet. La conversación con los pesos locales funciona sin una cuenta ni tarifa por token. Sigue consumiendo energía, memoria y tiempo de cómputo. Los modelos tienen límites de contexto y la calidad depende del equipo y de los pesos elegidos.
- El modo automático usa la API local de Ollama en `127.0.0.1:11434`. Omite etiquetas de nube y modelos que anuncian un servidor remoto. Si quieres desactivar también las funciones de nube de Ollama, inícialo con `OLLAMA_NO_CLOUD=1`. Usa una instalación local de confianza.
- Se incluyen hasta diez mensajes recientes, con un máximo de 3200 caracteres en conjunto, hasta 1800 caracteres de recuerdos y preferencias por agente y extractos de los aportes. La imagen se envía únicamente a la llamada del agente visual, inicialmente Iris. Si asignas un proveedor externo, puede recibir contexto y cobrar por el uso. Revisa el [catálogo de modelos y agentes](CATALOG.md). Las funciones del navegador, el dictado y los sitios externos tienen sus propias conexiones y políticas.
- Sin modelo puedes probar `¿Qué hora es?`, `¿Cuánto es el 15% de 200?` o `(12 + 8) entre 4`. La calculadora usa precisión de coma flotante y limita los valores intermedios a 10¹⁵. También funcionan las órdenes de memoria y las acciones compatibles.
- Si la descarga se corta, vuelve a solicitar el mismo modelo. Si un modelo no responde, comprueba que Ollama esté abierto y prueba otro más pequeño. Para comprobar el motor desde una terminal usa `ollama list` y `ollama run qwen2.5:0.5b`.
