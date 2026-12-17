# Dictado privado en español

Mark puede convertir tu voz en texto en el mismo equipo con [Vosk](https://alphacephei.com/vosk/). La instalación requiere internet una vez. Para dictar, este motor usa el micrófono autorizado en el navegador y procesa grabaciones de hasta 45 segundos. El motor local no guarda el audio en disco. El texto enviado a Mark se trata como cualquier mensaje escrito, según tus ajustes de memoria.

## Instalación opcional

La opción más sencilla es **Ajustes → Instalar dictado local**. Si prefieres la terminal, sigue estos pasos.

Cierra Mark y abre una terminal en la carpeta que contiene `mark.py`. Ejecuta el comando de tu sistema.

| Sistema | Comando |
|---|---|
| Windows | `py -3 voice.py --install` o `python voice.py --install` |
| macOS y Linux | `python3 voice.py --install` |

Mark descarga el modelo español pequeño de Vosk 0.42 (unos 40 MB), comprueba su SHA-256, instala el motor en un entorno Python privado y hace una prueba con silencio. Espera el mensaje de instalación correcta y vuelve a abrir Mark. Concede acceso al micrófono cuando quieras dictar.

**Revisa la transcripción antes de enviar.** Prueba en un lugar tranquilo con «Recuerda que vivo en Colombia». Los nombres ingleses y las cifras pueden ser difíciles de reconocer. Si eliges dictado del navegador, su proveedor podría procesar tu audio en línea.

## Si algo falla

- En Linux, si falta `venv` o `ensurepip`, instala el paquete de entornos virtuales de tu versión de Python. En Debian y Ubuntu suele ser `python3-venv`.
- Si la descarga no funciona, puedes obtener [el ZIP de Vosk en español](https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip) y copiarlo junto a `voice.py`. Añade `--zip vosk-model-small-es-0.42.zip` al comando de instalación. El instalador sigue comprobando la integridad y necesita acceso a PyPI para las dependencias.
- Si cambiaste de Python o la instalación se dañó, cierra Mark, mueve las carpetas `voz` y `vosk-model-small-es-0.42` a otro lugar y repite el comando. Ambas se encuentran en `%USERPROFILE%\.kowalski` en Windows o `~/.kowalski` en macOS y Linux. Conserva los demás archivos.
- Vosk 0.3.45 necesita una distribución compatible con tu sistema y procesador. Si PyPI no ofrece una, puedes seguir usando el teclado.
