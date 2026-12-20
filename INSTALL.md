# Instalar Mark en tu computador

## Primera vez

1. Descarga el ZIP de Kowalski y **extrae toda la carpeta**. Déjala en una ubicación que reconozcas, por ejemplo Documentos.
2. Abre el archivo que corresponda a tu equipo.

   | Sistema | Archivo | Cómo abrirlo |
   | --- | --- | --- |
   | Windows | `Iniciar.cmd` | Doble clic. Si ves dos archivos «Iniciar», activa las extensiones de archivo en el Explorador. |
   | macOS | `Iniciar.command` | Doble clic en Finder. Si faltan permisos, usa la alternativa con Terminal de abajo. |
   | Linux | `Iniciar.sh` | Elige **Ejecutar en terminal** en tu gestor de archivos o usa Terminal. |

3. Mark necesita **Python 3.10 o posterior**. Si falta y hay un gestor compatible, el iniciador pedirá permiso para instalarlo. Responde **S** para aceptar o **N** para hacerlo por tu cuenta. El gestor puede pedir una contraseña del sistema o mostrar sus condiciones.
4. **Ollama es opcional.** Si aparece la oferta de instalarlo, elige **S** para conversar con una IA local o **N** para empezar con las tareas, notas y comandos básicos. También puedes instalarlo más adelante.
5. Mantén abierta la terminal mientras usas Mark. En el navegador pulsa **Primeros pasos → Lo esencial → Guardar y continuar**. Elige **Guardar mi primera idea** y prueba a escribir o dictar «Mi color favorito es azul». Pulsa **Guardar idea** y luego **Ver memoria**. Para detener el servidor, vuelve a la terminal y pulsa **Ctrl+C**. Al volver, abre el mismo iniciador.

El iniciador usa WinGet en Windows, Homebrew si ya está disponible o uno de los gestores de Linux compatibles (APT, DNF, Pacman). La disponibilidad de Ollama y la versión de Python dependen de los repositorios de tu sistema.

## Activar la IA local

Si todavía te falta el motor, instala [Ollama](https://ollama.com/download) desde su sitio oficial, ábrelo y reinicia Mark. En **Ajustes → Inteligencia artificial**, pulsa **Comprobar conexión** si hace falta y elige una descarga. Mark te mostrará el tamaño antes de confirmar. Para empezar con una descarga pequeña, prueba `qwen2.5:0.5b`. Si tu equipo tiene más memoria, `qwen3:4b` puede ofrecer mejores respuestas. Consulta [la guía de modelos](MODELS.md).

La descarga requiere internet y espacio en disco. Las consultas locales no tienen tarifa por token. La velocidad, el tamaño del contexto y la calidad dependen del modelo y del equipo. Para editar vídeo también necesitarás [FFmpeg](https://ffmpeg.org/download.html) disponible en la terminal. Puedes abrir la carpeta de memoria desde [Obsidian](https://obsidian.md/download) si lo usas.

## Si el iniciador no abre

- En Windows o macOS puedes instalar [Python](https://www.python.org/downloads/) directamente. En Windows activa **Add Python to PATH** si aparece. En Linux instala `python3` desde el gestor de tu distribución. Vuelve a abrir la terminal después de instalar.
- Abre una terminal **en la carpeta que contiene `mark.py`**. En Windows escribe `py -3 -X utf8 mark.py` o `python -X utf8 mark.py`. En Mac y Linux escribe `bash Iniciar.sh` o `python3 -X utf8 mark.py`. Mark usa la biblioteca estándar de Python, sin paquetes que instalar con pip.
- Si tu sistema bloquea la ejecución, verifica el origen de la descarga antes de continuar. Mantén activas las protecciones de seguridad.
- Para comprobar Ollama, abre una nueva terminal y escribe `ollama list`. Si falla, comprueba que la aplicación está abierta. En Linux también puedes iniciar el servicio en otra terminal con `ollama serve`.

## Instalación asistida con OpenCode o Codex

Abre la carpeta extraída **en el computador que quieres controlar** y dale al asistente esta instrucción.

> Lee INSTALL.md. Comprueba que Python sea 3.10 o posterior. Si hace falta instalar software, explícame qué va a descargar y pídeme permiso. Usa el iniciador de mi sistema o el comando manual equivalente. Comprueba que Mark abra en el navegador y responda a «Mis tareas». Dime si falta Ollama y cómo elegir un modelo gratuito local. Conserva mis archivos y mantén el servidor privado.

Si lo ejecutas en una máquina remota, las aplicaciones y los archivos que controla pertenecen a esa máquina. Instala Mark en tu portátil para actuar allí.
