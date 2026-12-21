# Música en la isla dinámica de Mark

Abre Kowalski en el equipo donde quieres ver la isla. No necesitas instalar un modelo ni crear una clave de API. La búsqueda y la reproducción requieren internet.

## Tu primera canción

1. Pulsa **Modo voz** o escribe en la conversación «Mark, coloca YouTube, reproduce Vicente Fernández El Rey, la canción».
2. Elige **Reproducir en la isla**. Mark intenta identificar el primer vídeo de la búsqueda. Si quieres una versión concreta, pega su enlace de YouTube en el chat.
3. Deja la pestaña abierta. El vídeo se reproduce en Mark y los controles aparecen en el centro del escritorio. Si el navegador pide un gesto para empezar, pulsa el botón de reproducción del vídeo.

![Isla de escritorio con los datos de una canción de prueba](docs/isla.png)

La captura muestra la ventana real con datos de reproducción simulados. También puedes pulsar **Isla dinámica** en la barra superior o abrir **Ajustes → Música** para escribir el título, dictarlo o probar un ejemplo.

## Usarla sobre otras aplicaciones

- Arrastra la isla por el fondo o el título. La flecha vertical alterna entre el centro y la parte superior. El botón con dos puntas compacta o amplía la isla.
- Los botones de reproducción pausan, reanudan y saltan diez segundos. El progreso se calcula con la posición y duración que informa el reproductor. Algunas transmisiones en directo no tienen una duración fija.
- La **X de la ventana flotante** oculta los controles y deja el vídeo abierto. Pulsa **Mostrar en escritorio** en Mark para recuperarlos. La **X del reproductor de Mark** detiene la música y cierra la isla.
- Para abrir la isla sin música pulsa **Isla dinámica → Mostrar isla en el escritorio**. Aparecerán el nombre de tu asistente y la hora.

## Pedir música sin confirmar cada título

En **Isla dinámica**, activa **Reproducir sin confirmar en modo voz**. El permiso se limita a esa pestaña y se desactiva al recargar. Puedes quitarlo en el mismo lugar. Los mensajes escritos, los enlaces y las acciones en otras aplicaciones siguen pidiendo confirmación.

![Configuración de la isla de YouTube en Kowalski](docs/isla-ajustes.png)

Con la opción activada, pulsa **Mostrar isla en el escritorio**. Al tocar el micrófono morado, la isla escucha una sola petición. La primera vez puede pedirte autorizar el dictado o el micrófono en Mark. Si tu navegador limita el micrófono en segundo plano, vuelve a la pestaña de Mark para dictar. El micrófono de la isla solo acepta música y controles. Para otras tareas, usa el chat o el modo voz de Mark.

| Di | Resultado |
| --- | --- |
| «Reproduce El Rey de Vicente Fernández» | Busca y prepara el primer vídeo de YouTube. |
| «Pausa la música» o «Reanuda la canción» | Controla la reproducción actual. |
| «Adelanta diez segundos» o «Retrocede diez segundos» | Cambia la posición del vídeo. |
| «Sube el volumen» o «Baja el volumen» | Ajusta el volumen del reproductor, en pasos de diez puntos. |
| «Detén la música» | Cierra el reproductor y la isla. |

## Si algo falla

- **No aparece el vídeo.** Si la búsqueda no devuelve un resultado reconocible, pulsa **Abrir resultados** y pega el enlace del vídeo elegido en Mark. Si el vídeo está restringido o no permite reproducción integrada, pulsa **Ver en YouTube**. Cuando lo abras en una pestaña externa, usa los controles de esa pestaña.
- **No se abre la ventana de escritorio.** Hace falta una sesión gráfica y Python con Tk. En Linux, el paquete suele llamarse `python3-tk`. En Windows puedes añadir Tcl/Tk desde el instalador de Python. En macOS puedes usar la distribución de Python de python.org. Algunas configuraciones de Wayland o de pantalla completa limitan las ventanas flotantes. Los controles siguen dentro de Mark. Si tu navegador ofrece **Ventana flotante**, también puedes pulsar ese botón de la barra superior.
- **La isla se ha cerrado sola.** Al cerrar Mark o perder la conexión con el navegador, la ventana se cierra tras unos segundos. Si se suspendió la pestaña, vuelve a ella y pulsa **Mostrar en escritorio**.

## Privacidad

Cuando autorizas una búsqueda, Mark envía el título a YouTube sin copiar las cookies de tu navegador. El reproductor oficial funciona desde un segundo puerto local separado de tus conversaciones. El navegador conecta con YouTube y puede enviar datos como tu dirección IP y el identificador del vídeo. La ventana de escritorio recibe el título, los tiempos, el estado y la disponibilidad del botón de micrófono. No recibe las claves de Mark, el historial ni la bóveda. Las solicitudes enviadas desde el chat se rigen por tus ajustes de historial y diario.

El dictado del navegador puede enviar audio a su proveedor. Para dictar en el equipo instala [Vosk](VOICE.md) desde **Ajustes → Dictado y vídeo**. El vídeo sigue necesitando conexión a YouTube.
