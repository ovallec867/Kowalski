# Probar una web Vite

Pega la dirección de un repositorio público de GitHub en **Probar repositorio**. Si la revisión reconoce un proyecto Vite compatible, podrás elegir un agente y confirmar la instalación. La primera compilación requiere [Docker](https://docs.docker.com/get-started/get-docker/) iniciado en modo de contenedores Linux, arquitectura x64 o ARM64. Usa un motor local de confianza y actualizado. Puedes revisar y guardar enlaces sin instalar Docker.

## Qué se instala

- Docker obtiene una imagen oficial de Node 22 Alpine identificada por su huella. La imagen queda en la caché de Docker. Si ya está disponible, se reutiliza.
- Kowalski descarga los paquetes necesarios desde `registry.npmjs.org` por HTTPS, sin redirecciones. Comprueba el SHA-512 de cada paquete contra el archivo de versiones del proyecto. El registro conocerá tu IP y los paquetes solicitados.
- Un contenedor temporal instala las dependencias con `npm ci --offline --ignore-scripts` y ejecuta el compilador de Vite. El contenedor no comparte carpetas ni el socket de Docker, funciona sin red y usa un usuario sin privilegios. El proyecto, las dependencias y la caché de npm se escriben en almacenamiento temporal. La compilación devuelve los archivos del sitio a la vista local.
- El instalador no ejecuta órdenes del README ni el script `build` del proyecto. **La configuración y los complementos de Vite sí pueden ejecutar código ajeno** dentro del contenedor. La revisión y la comprobación de integridad no garantizan que un proyecto sea seguro. Abre solo proyectos de fuentes que reconozcas.

## Compatibilidad

Se necesitan `index.html`, `package.json` y `package-lock.json` v2 o v3 en la raíz, con Vite como dependencia directa. Se admiten proyectos independientes que generen archivos estáticos. Las aplicaciones con servidor, credenciales, monorepos, módulos de Git, pasos de compilación personalizados o scripts de instalación obligatorios pueden necesitar una integración específica.

La prueba limita las descargas a 24 MiB por paquete y 128 MiB en total. El sitio resultante admite 1.500 archivos de hasta 12 MiB y 48 MiB en total. La copia comprimida debe caber en 26 MiB. Se solicita a Docker un máximo de dos CPU, 1 GiB y 128 procesos. La aplicación efectiva de esos límites depende del motor y del sistema. Cada fase de descarga o compilación tiene un plazo de unos 90 segundos. Si una fase falla, no se intenta ejecutar el proyecto fuera del contenedor.

## Prueba opcional para desarrollo

Con Docker iniciado, ejecuta `KOWALSKI_TEST_DOCKER=1 python3 -m unittest -v test_repo_runtime` en Linux o macOS. La prueba usa un paquete de muestra construido en memoria, comprueba el aislamiento y verifica que se omitan los scripts. Solo la primera ejecución puede necesitar descargar la imagen oficial.
