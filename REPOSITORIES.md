# Probar un repositorio con Mark

Pega la dirección de un proyecto público en el chat, por ejemplo `https://github.com/omarzamurai/dino`. También puedes decir «Mis repositorios» o ir a **Ajustes → Repositorios → Probar repositorio**. Usa el enlace principal sin credenciales, ramas ni nombres de archivos.

1. **Revisa los avisos.** Mark descarga una copia de la rama predeterminada sin ejecutar su código. Comprueba rutas, tamaños, enlaces simbólicos, indicios de claves privadas, código descargado para ejecución directa y ciertos scripts. Descarta las copias bloqueadas. Si detecta binarios precompilados, solo deja explorar la copia en modo de lectura.
2. **Pide otra opinión si quieres.** Cuando hay un agente de seguridad como Ada, su botón permite consultar un modelo local de Ollama con el informe y fragmentos del HTML y los manifiestos. No se le dan herramientas, acceso al historial ni capacidad de autorizar la instalación. Las comprobaciones automáticas y el modelo pueden pasar por alto riesgos. Prueba únicamente proyectos de confianza.
3. **Elige al responsable.** La sugerencia compara el nombre del proyecto, palabras del README y el tipo de archivos con el perfil de tus especialistas. Puedes aceptar, escoger otro o abrir **Crear agente** con una propuesta editable. El menú muestra la especialidad del agente seleccionado.
4. **Confirma la preparación** de la página o del explorador y ábrelo. Si prefieres ver la versión publicada por sus autores, usa **Buscar página publicada**. Mark consulta la ficha de GitHub. Si hay un enlace HTTPS compatible o una dirección de GitHub Pages, verás el dominio antes de abrirlo. El sitio externo tiene sus propios permisos y puede diferir de la copia revisada.

![Revisión de Dino y selección del agente en Kowalski](docs/repositorios.png)

## Qué podrás abrir

| Tipo de proyecto | Qué prepara Mark |
| --- | --- |
| Sitio HTML con sus recursos | Una copia local en una pestaña aislada. Algunas funciones que dependen de servidores, almacenamiento, red externa, cámara o formularios pueden quedar deshabilitadas. |
| Vite con versiones fijadas en npm | Descarga dependencias verificadas y compila en un contenedor sin red. Requiere [Docker y una estructura compatible](RUNTIME.md). Puedes elegir **Solo explorar** incluso si falla la compilación. |
| Repositorio sin web compatible | Genera un explorador con buscador, documentos, ejemplos, dependencias y un índice parcial de funciones y clases de Python y JavaScript. El código se muestra como texto. |
| Funciones sencillas de Python | En el explorador podrás rellenar un formulario, confirmar y ver el resultado como texto. Requiere Docker. Lee el archivo antes de probarlo, ya que al cargarlo también se ejecuta su código de inicio. |

El explorador admite hasta 24 funciones públicas de módulos Python pequeños en la raíz, sin decoradores ni parámetros opcionales y con hasta ocho argumentos de tipo `int`, `float`, `str` o `bool`. Por ejemplo, una función `def sumar(a: int, b: int): return a + b` genera dos campos. Al confirmar, Docker usa una imagen oficial fijada de Python 3.13 Alpine que puede descargarse la primera vez. Solo recibe el módulo elegido y los valores del formulario. El contenedor temporal trabaja sin red ni carpetas compartidas, con un usuario sin privilegios, un plazo de 10 segundos y una salida limitada a 16 KiB. Usa ejemplos sin datos privados. Los proyectos que requieren paquetes externos, aplicaciones de escritorio o servicios propios necesitan una integración específica.

## Biblioteca y privacidad

- En **Agentes** abre la carpeta del especialista para ver sus proyectos. Si le escribes con `@nombre`, puede recibir como contexto el nombre y el tema de las copias asignadas. Esto también se aplica a proveedores externos si los configuraste. La asignación conserva la referencia y no entrena el modelo.
- La biblioteca mantiene hasta 30 proyectos en `~/.kowalski/repositories.db` o en el directorio de `--home`. La copia y el informe quedan fuera de Obsidian y se almacenan sin cifrar. El identificador de diez caracteres corresponde al comienzo del SHA-256 del ZIP revisado. Antes de preparar el proyecto se comprueba la huella completa.
- Pegar otra vez el mismo enlace recupera la copia existente. Para probar una revisión posterior, elimina la copia desde la biblioteca y vuelve a pegar el enlace. El original de GitHub permanece intacto. Si quitas al especialista, puedes reasignar sus proyectos. Restaurar uno de los originales recupera sus asociaciones pendientes.
- Se admiten hasta 5.000 entradas, 26 MiB comprimidos, 64 MiB descomprimidos y 16 MiB por archivo. El servidor mantiene hasta tres vistas locales simultáneas en puertos independientes. Para reabrir una que haya caducado, utiliza la biblioteca. Cerrar Mark detiene las vistas.
- Abrir la pestaña de un proyecto estático permite que el navegador ejecute sus scripts dentro de un marco restringido. El explorador de lectura tiene un origen independiente. La revisión funciona sin Docker y sin IA. La descarga inicial de GitHub requiere conexión.

## Pruebas

Desde la raíz del proyecto, `python3 -m unittest -q` usa archivos de prueba locales. Para probar también los contenedores en Linux o macOS, inicia Docker y ejecuta `KOWALSKI_TEST_DOCKER=1 python3 -m unittest -q`. Con Playwright y Chromium instalados, `KOWALSKI_TEST_DOCKER=1 python3 checks/repos_browser.py` comprueba el recorrido desde el chat hasta la vista web y la ejecución de un ejemplo.
