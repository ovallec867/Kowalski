# La voz de Mark

## Escuchar respuestas

Pulsa el altavoz de una respuesta para escucharla. El altavoz superior activa la lectura automática. En **Modo voz**, Mark lee sus respuestas y vuelve a escuchar. Pulsa **Esc** para detener la lectura.

### Elegir una voz local

En **Ajustes → Voz del asistente** puedes probar varias voces en español con **Escuchar**. Elige el ritmo que te resulte más cómodo y pulsa **Guardar voz**. La prueba local funciona aunque tengas configurada una API. Para usar siempre la voz elegida, desactiva **Usar una API de voz**.

- **Equipo** usa una de las voces en español que tu navegador identifica como locales. Puedes elegir una de la lista. La opción automática da preferencia al español de Colombia.
- **Claude** habla en español de México, con un ritmo sereno.
- **Daniela** habla en español de Argentina, con una entonación cálida.

Si eliges **Claude** o **Daniela** por primera vez, confirma **Instalar**. Mark descarga las dos voces de GitHub y el motor de PyPI, unos 72 MB en total según el sistema. Comprueba las huellas SHA-256 de los modelos y genera una prueba de cada voz en tu equipo. Puede tardar varios minutos. Después puedes escuchar las respuestas sin internet, incluso si tu navegador no tiene voces en español. El dictado se instala por separado.

El motor requiere un Python compatible con los paquetes binarios de sherpa-onnx 1.13.8 y soporte de `venv`. En equipos lentos la primera frase puede tardar unos segundos. Si la síntesis falla, Mark intenta usar la voz del sistema y conserva el texto en pantalla. Para quitar los modelos o reparar una instalación dañada, selecciona **Equipo**, guarda, cierra Mark y retira solo la carpeta `lectura-v1` en `%USERPROFILE%\.kowalski` (Windows) o `~/.kowalski` (macOS y Linux). Puedes volver a instalarlos desde Ajustes.

#### Procedencia y licencias

El instalador obtiene los paquetes Piper de [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models). Cada paquete conserva su ficha `MODEL_CARD` en `lectura-v1`. Para usos públicos o comerciales revisa las condiciones de las voces, los datos y los componentes incluidos.

| Voz | Modelo | Datos de entrenamiento según la ficha |
|---|---|---|
| Claude | `vits-piper-es_MX-claude-high-int8` | [HirCoir](https://huggingface.co/spaces/HirCoir/Piper-TTS-Spanish) · Apache 2.0 |
| Daniela | `vits-piper-es_AR-daniela-high-int8` | [OpenSLR 61](https://www.openslr.org/61/) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), entrenamiento de [larcanio](https://huggingface.co/larcanio/piper-voices) |

### Conectar una API de voz opcional

1. Activa **Usar una API de voz** y selecciona el formato del servicio en **Ajustes → Voz del asistente**.
2. Escribe la URL. Usa HTTPS con un servidor público o HTTP en el propio equipo, por ejemplo `http://127.0.0.1:8880/v1/audio/speech` si ya tienes un servicio compatible en ese puerto. Evita poner la clave en la dirección. Mark rechaza credenciales, parámetros de consulta, fragmentos y redirecciones.
3. Si tu proveedor requiere autenticación, elige la cabecera y escribe la clave. **Authorization · Bearer** añade el prefijo automáticamente. **X-API-Key** y **xi-api-key** envían la clave sin prefijo.
4. Pulsa **Guardar y probar** y confirma la conexión. Mark envía una frase de prueba. Si falla, intenta leerla con una voz local. Para volver al modo local, desmarca la API y guarda los cambios.

| Formato | Dirección y datos de la petición POST en JSON |
|---|---|
| Compatible con OpenAI | URL completa del servicio de síntesis. Usa los campos `input`, `model` y `voice`. Configura el modelo y el nombre de voz que admite tu proveedor. |
| ElevenLabs | URL base hasta `/v1/text-to-speech`. Mark añade el ID de voz a la ruta y envía `text` y `model_id`. |
| JSON simple | URL completa de un servicio que recibe `{"text":"Hola"}`. |

El servicio debe devolver audio binario reproducible por tu navegador, como `audio/mpeg` o `audio/wav`, de hasta 6 MB. Cada lectura cubre los primeros 1600 caracteres. Un fallo de conexión, autenticación o reproducción activa el intento de lectura local.

**Privacidad y costes.** La API recibe el texto leído, que puede contener avisos, notas o datos personales. Elige un servicio de confianza y consulta sus tarifas. El dictado del micrófono se configura por separado. La clave se guarda sin cifrar en el archivo privado `speech.key` dentro de la carpeta de configuración de Mark. Protege esa carpeta y evita sincronizarla. La interfaz solo indica si hay una clave. Cambiar de dirección, formato o cabecera descarta la clave guardada. Para eliminarla manualmente, marca **Eliminar la clave al guardar** y pulsa **Guardar voz**.

## Dictado privado en español

Mark puede convertir tu voz en texto en el mismo equipo con [Vosk](https://alphacephei.com/vosk/). La instalación requiere internet una vez. Para dictar, este motor usa el micrófono autorizado en el navegador y procesa grabaciones de hasta 45 segundos. El motor local no guarda el audio en disco. El texto enviado a Mark se trata como cualquier mensaje escrito, según tus ajustes de memoria.

### Instalación opcional

La opción más sencilla es **Ajustes → Dictado y vídeo → Instalar dictado local**. Si prefieres la terminal, sigue estos pasos.

Cierra Mark y abre una terminal en la carpeta que contiene `mark.py`. Ejecuta el comando de tu sistema.

| Sistema | Comando |
|---|---|
| Windows | `py -3 voice.py --install` o `python voice.py --install` |
| macOS y Linux | `python3 voice.py --install` |

Mark descarga el modelo español pequeño de Vosk 0.42 (unos 40 MB), comprueba su SHA-256, instala el motor en un entorno Python privado y hace una prueba con silencio. Espera el mensaje de instalación correcta y vuelve a abrir Mark. Concede acceso al micrófono cuando quieras dictar.

**Revisa la transcripción antes de enviar.** Prueba en un lugar tranquilo con «Recuerda que vivo en Colombia». Los nombres ingleses y las cifras pueden ser difíciles de reconocer. Si eliges dictado del navegador, su proveedor podría procesar tu audio en línea.

### Si algo falla

- En Linux, si falta `venv` o `ensurepip`, instala el paquete de entornos virtuales de tu versión de Python. En Debian y Ubuntu suele ser `python3-venv`.
- Si la descarga no funciona, puedes obtener [el ZIP de Vosk en español](https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip) y copiarlo junto a `voice.py`. Añade `--zip vosk-model-small-es-0.42.zip` al comando de instalación. El instalador sigue comprobando la integridad y necesita acceso a PyPI para las dependencias.
- Si cambiaste de Python o la instalación se dañó, cierra Mark, mueve las carpetas `voz` y `vosk-model-small-es-0.42` a otro lugar y repite el comando. Ambas se encuentran en `%USERPROFILE%\.kowalski` en Windows o `~/.kowalski` en macOS y Linux. Conserva los demás archivos.
- Vosk 0.3.45 necesita una distribución compatible con tu sistema y procesador. Si PyPI no ofrece una, puedes seguir usando el teclado.
