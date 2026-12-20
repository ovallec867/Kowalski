# Personalizar agentes y modelos

## Crea tu primer agente

1. Abre **Agentes → Crear agente** y escribe `Nora` en **Nombre**.
2. En **Descripción breve**, escribe «Organización semanal». En **Rol e instrucciones del sistema**, prueba «Ordena las tareas por urgencia y estima el tiempo de cada una. Pregunta si falta una fecha».
3. Deja **Usar el modelo general** o elige un modelo activo. Pulsa **Guardar agente**.
4. En el chat, prueba «@Nora organiza mi tarde. Tengo una reunión a las cuatro y dos informes por preparar». También puedes usar **Consultar** en la tarjeta de Nora.

El lápiz permite cambiar el nombre, la especialidad, las instrucciones y el modelo de cualquier agente, incluido Mark. Los nombres admiten de 1 a 32 letras, números, guiones o guiones bajos, empiezan con una letra y deben ser únicos incluso al quitar tildes. `equipo` está reservado. La especialidad admite hasta 120 caracteres y las instrucciones hasta 2000.

Puedes decir «Enséñale a Nora que prefiero bloques de 25 minutos». Las enseñanzas son preferencias guardadas en [la memoria Markdown](MEMORY.md). Se asocian al nombre. Si lo cambias, actualiza las preferencias anteriores para que sigan aplicándose al mismo agente.

## Repositorios y eliminación

La carpeta **Repositorios** de cada tarjeta abre la biblioteca filtrada por ese agente. Si al probar un proyecto necesitas una especialidad nueva, pulsa **Crear agente** en su informe, revisa las instrucciones y el modelo, y guarda. El agente quedará seleccionado para que confirmes la asignación.

Para eliminar un especialista, pulsa la papelera de su tarjeta y confirma. Se borran sus instrucciones y su asignación de modelo. Los modelos, los proyectos, el historial y las notas permanecen. Revisa las preferencias guardadas si vuelves a usar el mismo nombre. El agente principal, inicialmente Mark, debe permanecer en el equipo para coordinar las respuestas.

Puedes **restaurar** un especialista original al pie de **Agentes**. Revisa su configuración antes de guardar. La plantilla recupera su función automática con las instrucciones originales. Si eliminas a Iris, el análisis de imágenes queda pausado hasta restaurarla para evitar enviar capturas a un proveedor distinto.

## Elige qué modelo responde

En **Ajustes → Modelos de IA y descargas**, elige el modelo general. El modo automático busca modelos locales activos e instalados en [Ollama](MODELS.md). Cada agente, incluido el principal, puede elegir su propio modelo en su tarjeta. Una asignación individual tiene prioridad sobre el ajuste general. Si desactivas el modelo de un agente, elige otro antes de consultarlo.

Cada especialista hace una llamada por separado. Mark reúne los aportes y genera la respuesta final con su propia asignación. Asegúrate de que su modelo también esté disponible. Cuando todos usan el ajuste general, cambiar ese ajuste afecta a todo el equipo.

- Las menciones como `@Nora` convocan a los agentes elegidos. Puedes mencionar varios en el mismo mensaje.
- `@equipo` consulta a los especialistas originales de código, estrategia, creación y crítica que sigan en el catálogo. Puedes añadir menciones de agentes personalizados.
- Sin mención, las palabras clave pueden convocar hasta dos especialistas originales. Al adjuntar una imagen se suma el agente de visión, inicialmente Iris, que necesita un modelo visual. Las funciones de delegación originales siguen asociadas a las mismas tarjetas aunque cambies sus nombres.

## Añade o importa un modelo

En **Ajustes → Modelos de IA y descargas** puedes editar un perfil con el lápiz o pulsar **Añadir modelo**. Para reutilizar una configuración, elige **Importar JSON** y revisa los datos antes de guardar. También puedes usar **Descargar ejemplo**. El archivo debe contener un único objeto JSON en UTF-8 de hasta 64 KiB.

```json
{
  "name": "Qwen local",
  "provider": "ollama",
  "model": "qwen3:4b",
  "endpoint": "",
  "context": 4096,
  "temperature": 0.35,
  "max_tokens": 900,
  "active": true,
  "vision": false
}
```

El archivo define un perfil. Los pesos del modelo se instalan por separado. Para Ollama, el identificador debe coincidir con la etiqueta de `ollama list`. Para un servidor compatible con la API de chat de OpenAI, usa `"provider": "openai"`, el identificador que acepte el servidor y una URL de API como `http://127.0.0.1:1234/v1`. Las conexiones externas requieren HTTPS. La URL debe terminar en `/v1` o `/chat/completions` y carecer de credenciales, parámetros y fragmentos.

| Campo | Uso |
| --- | --- |
| `name`, `provider`, `model` | Obligatorios. Nombre para mostrar, proveedor y etiqueta o identificador. |
| `endpoint` | Obligatorio para `openai`. Déjalo vacío para `ollama`. |
| `context` | De 512 a 131072 tokens. Para APIs compatibles se estima el espacio de texto y se recorta primero el historial antiguo. |
| `max_tokens` | Máximo de salida, de 1 a 32768, dentro del contexto. Reserva espacio para las instrucciones, el historial y la pregunta. |
| `temperature` | De 0 a 2. Un valor menor reduce la variación de las respuestas. |
| `active` | Activa o desactiva el uso del perfil. |
| `vision` | Permite imágenes cuando el modelo las admite. Para Ollama se estima inicialmente por el nombre y se comprueba la capacidad al usar una imagen. |

Los valores del ejemplo son los predeterminados para los campos opcionales. Los modelos de Ollama detectados sin editar ajustan automáticamente el contexto y la longitud de respuesta. Los ajustes del catálogo se guardan en el equipo y permanecen al reiniciar. Si dos pestañas editan la misma versión, actualiza la segunda antes de volver a guardar.

## Privacidad, claves y costes

La selección automática usa únicamente Ollama local. **Al asignar una API externa, sus servidores pueden recibir tu mensaje, historial reciente, recuerdos relevantes, preferencias y aportes de otros agentes.** Solo se envía la imagen al modelo visual, pero su descripción puede llegar al resto. Una asignación externa también se aplica cuando Mark convoca a ese especialista por palabras clave. Comprueba el proveedor, su política de tratamiento de datos y sus tarifas. Cada llamada puede generar un cargo.

Importa únicamente perfiles de confianza y sin secretos. Para un proveedor que necesite autenticación, edita el perfil y escribe la clave en el campo específico. La aplicación la envía como token de portador al destino guardado. Puedes eliminarla al editar el modelo. Cambiar la URL o el proveedor descarta la clave anterior.

Los perfiles y claves se guardan en texto sin cifrar en `~/.kowalski/catalog.json` o en el directorio indicado con `--home`. En sistemas POSIX, el archivo nuevo tiene permisos de lectura y escritura solo para el propietario. Protege tu cuenta, la carpeta y sus copias de seguridad. La interfaz indica si hay una clave guardada y omite su valor al cargar el catálogo.
