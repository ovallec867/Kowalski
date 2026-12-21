# Acciones de Mark

Di o escribe una orden por turno. Revisa la propuesta antes de confirmarla. Puedes probar estos comandos sin instalar un modelo. Las aplicaciones, el cursor y los archivos corresponden al equipo que ejecuta Mark.

## Navegador y aplicaciones

| Prueba | Qué hará Mark |
| --- | --- |
| `Abre YouTube` | Pedirá al sistema que abra la página en tu navegador. |
| `Abre YouTube y busca jazz instrumental` | Abrirá la página de resultados. Tú eliges qué reproducir. |
| `Pon jazz instrumental en YouTube` | Intentará abrir el primer video que encuentre para ese título. |
| `Abre https://youtu.be/aqz-KE-bpKQ?t=30` | Abrirá el video desde el segundo 30. También puedes pegar el enlace solo. |
| `Busca en Google recetas con lentejas` | Enviará esa búsqueda a Google al abrir el navegador. |
| `Busca parques en Google Maps` | Buscará lugares en Maps. |
| `Busca en GitHub ffmpeg` | Abrirá los resultados en GitHub. |
| `Abre Steam` | Iniciará Steam si ya está instalado. Tú controlas descargas y compras. |
| `Abre VS Code` | Pedirá al sistema que inicie el editor. |
| `Abre Obsidian` | Iniciará Obsidian si está instalado. |
| `Mueve el cursor a 320 240` | Moverá el puntero 320 unidades a la derecha y 240 hacia abajo desde la esquina superior izquierda. |

También puedes pedir Gmail, Google Drive, Google Calendar, Google Docs, Google Sheets, Google Meet, YouTube Music, Wikipedia, Spotify, WhatsApp Web, Canva y Twitch. Entre las aplicaciones admitidas están Calculadora, el editor de texto del sistema, VLC y Kdenlive. Mark utiliza nombres de aplicaciones y páginas predefinidas. No ejecuta comandos de consola ni instala software a partir del chat.

La confirmación de apertura indica que se envió la solicitud al sistema. Comprueba que se abrió la ventana. Una aplicación instalada en un directorio personalizado podría requerir que la abras manualmente. No envíes datos sensibles en búsquedas.

### Videos de YouTube

Elige **Reproducir en la isla** para controlar el vídeo desde una ventana que puedes mover sobre el escritorio. Con **Abrir en YouTube** se abre en el navegador habitual. La [guía de la isla](MUSIC.md) explica cómo pedir música por voz y cómo funciona el permiso opcional de la pestaña.

Para abrir un video concreto, pega su enlace en el chat y confirma. Mark admite enlaces de YouTube para videos, Shorts, directos y reproductores integrados, además de los enlaces cortos de `youtu.be`. Reconstruye la dirección de reproducción en HTTPS con el identificador del video y la posición inicial (`t`, `start` o `#t`). Descarta los parámetros de seguimiento y la lista de reproducción. El enlace original puede quedar en el historial del chat y en el diario si lo tienes activo.

Para elegir por voz, di «Reproduce jazz instrumental en YouTube». Tras confirmar, Mark consulta la página de resultados de YouTube sin usar tus cookies e intenta identificar el primer video. Si tarda en responder, cambia el formato o pide consentimiento, puedes abrir los resultados y elegir otra versión. El navegador o YouTube pueden pedirte pulsar el botón de reproducción.

### Movimiento del cursor

El movimiento del cursor está previsto para Windows, macOS y Linux con X11. Las coordenadas son enteras desde cero, dentro de la pantalla principal o del escritorio X11. Suelta los botones antes de confirmar. No se emiten clics ni pulsaciones. En Wayland esta función está desactivada.

## Archivos y seguridad

Empieza con `Abre mi carpeta`. Copia allí los archivos que quieras utilizar. Elige archivos de confianza y conserva tus propios respaldos. Usa nombres como `ideas.txt` o `plan semanal.md`, sin rutas ni subcarpetas. Se excluyen los enlaces y los nombres ocultos.

1. `Crea el archivo ideas.txt con Grabar un tutorial`
2. `Añade a ideas.txt: Preparar el guion`
3. `Reemplaza en ideas.txt: tutorial por curso`
4. `Lee ideas.txt`
5. `Abre ideas.txt en VS Code`

Mark puede listar hasta 100 archivos con `Lista mis archivos`. La lectura y edición del texto admiten UTF-8, extensiones TXT y MD y un máximo de 16 KiB. El reemplazo cambia la primera coincidencia exacta. Cada edición desde el chat guarda una copia del texto previo en un archivo cuyo nombre termina en `.bak`. Si necesitas recuperarlo, abre la carpeta y copia ese respaldo a otro archivo con su extensión original. Las ediciones hechas directamente en tu editor dependen de su propia política de copias.

`Lee ideas.txt` mostrará el contenido en la conversación. Evita usarlo con contraseñas, claves privadas u otros datos delicados.

Para revisar la integridad de una descarga, pide `Calcula el hash de paquete.zip` y compara el resultado con el SHA-256 de la fuente oficial. También puedes escribir `Verifica paquete.zip con SHA-256` seguido de un espacio y los 64 dígitos hexadecimales de la referencia. Una coincidencia indica que ambos archivos tienen el mismo resumen. No garantiza que un archivo sea seguro.

## Crear y recortar videos

Instala [FFmpeg](https://ffmpeg.org/download.html) con soporte de libx264 y comprueba en una terminal que `ffmpeg -version` responde. Cierra y vuelve a abrir Mark si acabas de instalarlo.

- `Crea un video con foto.jpg de 5 segundos` genera un MP4 de imagen fija llamado `foto-0-5.mp4`. También admite PNG y JPEG.
- `Recorta video.mp4 de 2 a 8 segundos` guarda el fragmento como `video-2-8.mp4`. Los tiempos son segundos enteros desde el inicio. También admite MOV, WEBM y MKV.

El original se conserva. Elige otro nombre de origen si el destino ya existe. La salida es H.264 a 25 cuadros por segundo, dentro de 1280 × 720, con la primera pista de audio en AAC cuando existe. Mark acepta archivos de hasta 512 MiB y fragmentos de 1 a 180 segundos. El procesamiento tiene un límite de cuatro minutos y requiere espacio temporal para copiar localmente el origen y el resultado. Evita tiempos que superen el final del video.
