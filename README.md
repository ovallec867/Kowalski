# Kowalski · Mark

Mark es un asistente personal en español para tu computador. Puedes hablarle, escribirle, guardar información en Markdown y confirmar acciones sobre tu escritorio. El servidor escucha solo en tu equipo. Puedes usar los comandos básicos sin cuenta, sin claves y sin instalar una IA.

[Descargar ZIP desde GitHub](https://github.com/ovallec867/Kowalski/archive/refs/heads/main.zip) · [Instalación paso a paso](INSTALL.md) · [Comandos](ACTIONS.md) · [Isla dinámica](MUSIC.md) · [Agentes y modelos](CATALOG.md) · [Modelos locales](MODELS.md) · [Tareas](TASKS.md) · [Memoria](MEMORY.md) · [Repositorios](REPOSITORIES.md) · [Voz](VOICE.md)

![Inicio de Mark en modo básico con accesos a tareas, ideas, recordatorios y YouTube](docs/inicio.png)

[Vista para pantallas pequeñas](docs/movil.png) · [Lista diaria de tareas](docs/hoy.png)

## Empieza aquí

1. Descarga el ZIP y **extrae toda la carpeta**. En Windows abre **Iniciar.cmd**, en macOS **Iniciar.command** y en Linux **Iniciar.sh**. Si no se abre, consulta [las alternativas de instalación](INSTALL.md).
2. Mantén abierta la terminal mientras usas Mark. Pulsa **Primeros pasos** y elige **Lo esencial** para tener una lista sencilla de tareas. Tu nombre es opcional. Puedes cambiar la vista en **Ajustes → Mi espacio**.
3. Pulsa **Recordatorio → Dictar**, di «Llamar al taller» y revisa el texto. También puedes escribirlo. Elige **Mañana**, indica la hora y pulsa **Programar aviso**. Déjalo abierto para recibir el aviso. Cuando quieras cerrar Mark, pulsa Ctrl+C en la terminal.

## Pide una canción

Di «Mark, pon El Rey de Vicente Fernández en YouTube» y elige **Reproducir en la isla**. La ventana aparece en el centro del escritorio, se puede arrastrar y te deja pausar o avanzar sin cambiar de aplicación. Pulsa **Isla dinámica** para configurar el micrófono o abrirla antes de pedir música. [Aprende a usar la isla](MUSIC.md).

![Isla dinámica de escritorio con una reproducción simulada](docs/isla.png)

## Cómo encontrar lo que necesitas

- **Qué puedo hacer** reúne 48 ejemplos por tema. Elige uno para llevarlo al chat, cámbialo y envíalo cuando quieras. Cada ejemplo indica si necesita IA o confirmación.
- **Buscar** (Ctrl+K o ⌘K) encuentra conversaciones, recuerdos, tareas, ejemplos y ajustes. Prueba «micrófono» o «bóveda». La búsqueda se realiza en el navegador.
- **Más herramientas** muestra Agentes y Repositorios si elegiste Lo esencial. Con **Todo a mano** los verás directamente en el menú.
- **Modo básico** permite guardar ideas, organizar tareas y programar avisos sin instalar un modelo. Para conversar con IA pulsa el indicador junto al nombre de Mark y sigue las instrucciones para [Ollama](https://ollama.com/download). La instalación ligera ocupa unos 400 MB y la recomendada, unos 2,5 GB. Para analizar capturas añade `qwen3-vl:2b` en **Ajustes → Modelos de IA y descargas** y mantén la selección automática.
- **Ajustes → Memoria, Obsidian y archivos** permite elegir la carpeta donde se guardan las tareas y los recuerdos. Puedes conservar la predeterminada. Obsidian es opcional.
- **Dictar** te permite revisar el texto. El navegador puede enviar el audio a un servicio externo. Para dictar sin conexión, abre **Ajustes → Dictado y vídeo** e instala el dictado local. **Modo voz** envía cada turno tras una pausa, lee la respuesta e intenta escuchar el siguiente turno. Sal con Esc.

Para instalarlo con OpenCode o Codex en tu portátil, copia esta petición en el asistente que tengas instalado allí.

> Instala y ejecuta Mark desde https://github.com/ovallec867/Kowalski en este equipo. Sigue INSTALL.md. Si ya tienes el repositorio, usa esa carpeta. Comprueba Python, inicia el asistente y prueba sus comandos. Ayúdame a instalar Ollama, Qwen 3 de 4B, la voz de Vosk y FFmpeg cuando sean compatibles. Pregúntame antes de instalar paquetes o descargar modelos y conserva mis archivos y configuraciones.

## Personaliza tu espacio

- En **Ajustes** puedes cambiar el modo oscuro. La primera vez se usa el tema del sistema. Tu elección queda en este navegador.
- Pega un enlace público de GitHub en la conversación o abre **Repositorios**. Mark revisa la copia y te recomienda un agente. Puedes elegir otro o crear uno. Consulta [qué proyectos se pueden probar](REPOSITORIES.md).
- En **Memoria → Ver mapa** explora los enlaces entre notas, busca una idea y ábrela en Obsidian. [Ver captura del mapa](docs/mapa.png).
- En **Agentes** crea, edita o elimina especialistas. Si cambias de idea puedes restaurar los originales. Mark permanece como coordinador. Define qué hace y elige un modelo del [catálogo de Ajustes](CATALOG.md). Para llevarte una definición de modelo de un equipo a otro puedes adaptar el ejemplo JSON. Los pesos de Ollama se descargan por separado.
- En **Ajustes → Voz del asistente** prueba las voces locales Claude y Daniela o la de tu equipo. También puedes configurar tu propia API. Si el proveedor falla, Mark busca una voz española local en el navegador. El [dictado y la lectura](VOICE.md) se configuran por separado.
- En **Tareas**, pulsa **Vista completa** si usas Lo esencial. Elige lista, Kanban, calendario o tabla. Los proyectos, el progreso y los avisos se calculan desde el [Markdown de la bóveda](TASKS.md). Abre una tarea para ver sus subtareas, duplicarla, archivarla o eliminarla. El archivo de tareas existente se conserva. Haz una copia de tu bóveda antes de actualizar si sincronizas desde varios equipos.

## Ideas para probar

| Di o escribe | Resultado esperado |
| --- | --- |
| Prueba https://github.com/omarzamurai/dino | Revisión del proyecto y propuesta de responsable |
| Pon jazz para estudiar en YouTube | Intenta abrir un video tras tu confirmación y muestra los resultados si no logra identificarlo |
| Abre YouTube y busca música para trabajar | Una propuesta para abrir los resultados en tu navegador |
| Abre Steam | Abre la aplicación instalada tras tu confirmación |
| Recuérdame mañana a las nueve y media llamar al taller | Crea una tarea con aviso a las 09:30 |
| ¿Qué tengo para hoy? | Muestra las tareas pendientes de hoy |
| Mis recordatorios | Consulta los próximos avisos y temporizadores activos |
| Tarea preparar mi propuesta comercial | Crea una tarea con casilla en Markdown |
| Recuérdame en 25 minutos descansar | Un temporizador persistente. Mantén la página abierta para que avise a tiempo |
| Enseña a Vega: usa pesos colombianos | Guarda una preferencia para futuras conversaciones |
| @equipo Evalúa mi idea de vender cursos de diseño | Ada, Luna, Vega y Bruno aportan ideas que Mark integra con el modelo elegido |
| Abre mi carpeta | Muestra dónde colocar documentos, imágenes y vídeos |
| Crea el archivo ideas.txt con Mi primer guion | Crea un archivo nuevo tras la confirmación |
| Calcula el hash de ideas.txt | Devuelve un SHA-256 para comprobar integridad |
| Recorta video.mp4 de 2 a 8 segundos | Produce un clip con FFmpeg en la carpeta elegida |
| Mueve el cursor a 320 240 | Desplaza el puntero sin hacer clic en escritorios compatibles |

Pulsa **Pantalla** para compartir una sola captura o **+** para adjuntar una imagen. Revisa la imagen antes de enviarla. Para resultados más precisos, recorta la región importante y especifica qué dato quieres extraer.

## Qué se guarda

- Las conversaciones de texto se guardan en el navegador. Puedes eliminarlas en **Ajustes**. No se conservan imágenes en el historial persistente de Mark. Evita enviar contraseñas o datos que no quieras guardar.
- Los recuerdos y tareas se escriben dentro de `Kowalski` en tu bóveda. Puedes activar una copia de mensajes y respuestas al diario. Si sincronizas esa carpeta, los datos pueden salir del equipo a través de tu servicio de sincronización. Archivar un recuerdo lo desactiva y lo conserva como cita.
- La configuración inicial usa `~/.kowalski` en tu carpeta de usuario. El historial, las notas y los ajustes locales se almacenan sin cifrado propio. Protege tu sesión del sistema operativo.
- El modo automático usa Ollama local en el puerto 11434. Los agentes pueden usar modelos diferentes. Si asignas una API, el proveedor puede recibir historial, instrucciones, tareas, recuerdos y aportaciones del equipo. El agente visual también puede enviar imágenes. Una API de voz recibe el texto que se lee en voz alta. Los proveedores externos pueden cobrar por el uso. Los perfiles y las claves de API se guardan en el equipo, sin cifrado propio, fuera de la bóveda predeterminada. No modifican los pesos del modelo.
- El dictado del navegador y algunas voces del sistema pueden usar servicios externos. Instala Vosk para reconocimiento local. La lectura en voz alta depende de las voces disponibles. El audio sintético, los acentos, los nombres y las cifras pueden generar errores. Usa dictado editable para información importante.
- El modelo responde con texto. Solo las órdenes reconocidas pueden solicitar acciones en el equipo. La confirmación caduca en tres minutos y solo admite un uso. Las notas, tareas y temporizadores se actualizan directamente. Las búsquedas aprobadas envían los términos al sitio elegido.

## Compatibilidad y límites

La base usa Python 3.10 o superior y un navegador actual. La descarga inicial de componentes requiere internet. La inferencia local evita facturación por token. El contexto, la longitud de respuesta, la memoria RAM y la velocidad siguen teniendo límites. Los modelos y programas externos tienen sus propias licencias. Comprueba las respuestas antes de usarlas para decisiones importantes.

La interfaz se adapta a pantallas pequeñas. El servidor controla el computador donde se ejecuta. De forma predeterminada, el enlace privado solo funciona allí. Para un móvil con un cliente SSH y un equipo donde **ya tengas acceso SSH seguro**, puedes usar un túnel local que redirija el puerto 8765 del móvil a `127.0.0.1:8765` del computador. Abre en el navegador del móvil el enlace privado completo impreso en la terminal. La pestaña guarda su propio historial. La captura y el micrófono corresponden al navegador que los concede. No expongas el servidor ni Ollama a internet y no compartas el enlace. No se incluye una aplicación nativa para teléfono o reloj.

Mark abre páginas y programas conocidos. Para cuentas, compras y descargas de juegos sigues usando sus interfaces. No hay control indiscriminado del escritorio, lectura continua de pantalla, ejecución de órdenes de shell desde el chat ni ataques a sistemas. El soporte de seguridad se centra en revisión defensiva y verificación de archivos. El vídeo permite recortar clips o producir un MP4 a partir de una foto.

## Desarrollo

Desde la raíz, ejecuta `python3 -m unittest -v` y `python3 mark.py`. En Windows puedes usar `py -3` en lugar de `python3`. Las pruebas HTTP y de memoria usan carpetas temporales. La integración de vídeo requiere FFmpeg y ffprobe. Para un perfil de prueba indica `--home /ruta/a/una/carpeta`, un puerto diferente con `--port 8766` y opcionalmente `--no-browser`. El motor de voz y Ollama siguen siendo del usuario del sistema.

Con Playwright para Python y Chromium, ejecuta cada archivo de `checks/` desde la raíz, por ejemplo `python3 checks/welcome.py`. Los ocho recorridos comprueban el inicio con dictado simulado, la búsqueda, la guía, las dos vistas de tareas, los repositorios, las voces y la isla con la API de YouTube simulada. Usan perfiles temporales, un servidor local y datos de prueba. Con un escritorio de pruebas, define `KOWALSKI_TEST_ISLAND=1` para que `checks/island.py` use la ventana real de Tk. Para incluir las pruebas de ejecución en contenedores debes tener Docker disponible y definir `KOWALSKI_TEST_DOCKER=1` antes de probar.

En la interfaz se incluyen [Inter](licenses/Inter.txt) y [los iconos Lucide](licenses/Lucide.txt). La organización funcional de [Dino](https://github.com/omarzamurai/dino) sirvió de referencia. La implementación de Kowalski es independiente.
