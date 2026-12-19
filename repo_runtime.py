"""Prueba opcional de Vite. Solo recibe archivos de la revisión aceptada por el usuario."""
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
from http.client import HTTPException
import json
import re
import secrets
import shutil
import struct
import subprocess
import tempfile
import threading
from time import monotonic
import unicodedata
from urllib.request import build_opener, HTTPRedirectHandler
from repo_review import safe_path

_MIB = 1024 * 1024
_IMAGE = "docker.io/library/node:22-alpine@sha256:83d923b3c7447fd998cbada9d918d67f64efc7375a104f4ce681f0e8cd496400"
_PACKAGE = r"(?:@[\w-][\w.-]*/)?[\w-][\w.-]*"
_PATH = re.compile(rf"node_modules/{_PACKAGE}(?:/node_modules/{_PACKAGE})*", re.ASCII)
_URL = re.compile(rf"https://registry\.npmjs\.org/{_PACKAGE}/-/[\w.+-]+\.tgz", re.ASCII)
_INSTALL = threading.BoundedSemaphore(1)
_FRAME = struct.Struct(">HI")
_INVALID = "El proyecto necesita un package-lock.json de npm v2 o v3 con paquetes públicos e integridad SHA-512."
_DOCKER = "Para compilar esta web, instala o inicia Docker con contenedores Linux y vuelve a intentarlo."
_OUTPUT = "Vite no entregó un sitio válido dentro de los límites de la prueba."


def _manifest(raw):
    try:
        value = json.loads(raw.decode("utf-8-sig"))
        if isinstance(value, dict):
            return value
    except (ValueError, RecursionError):
        pass
    raise ValueError(_INVALID)


def _check(files):
    if "package.json" not in files or "index.html" not in files:
        raise ValueError("La compilación requiere un proyecto Vite con index.html y package.json en la raíz.")
    if len(files) > 5000:
        raise ValueError("La prueba admite hasta 5.000 archivos.")
    size = 0
    for name, content in files.items():
        if not isinstance(name, str) or not safe_path(name) or not isinstance(content, bytes):
            raise ValueError("Ruta o contenido de proyecto no válido.")
        if any(part in (".git", ".npmrc", "node_modules", "npm-shrinkwrap.json")
               or part == ".env" or part.startswith(".env.") and part != ".env.example"
               for part in name.lower().split("/")):
            raise ValueError("El proyecto incluye ajustes, secretos o dependencias locales incompatibles.")
        size += len(content)
        if len(content) > 16 * _MIB or size > 64 * _MIB:
            raise ValueError("El proyecto supera el límite de la prueba.")
    manifest = _manifest(files["package.json"])
    deps = {}
    for field in ("dependencies", "devDependencies", "optionalDependencies"):
        group = manifest.get(field, {})
        if not isinstance(group, dict):
            raise ValueError(_INVALID)
        for package, version in group.items():
            if (not re.fullmatch(_PACKAGE, package, re.ASCII) or not isinstance(version, str)
                    or not re.fullmatch(r"[a-zA-Z0-9~^=<>.*| +_-]{1,150}", version)):
                raise ValueError("La prueba admite dependencias npm con versión, sin enlaces ni rutas locales.")
        deps.update(group)
    if "vite" not in deps or "workspaces" in manifest:
        raise ValueError("La compilación admite proyectos Vite independientes.")
    lock = _manifest(files.get("package-lock.json", b""))
    packages = lock.get("packages")
    if (lock.get("lockfileVersion") not in (2, 3) or not isinstance(packages, dict)
            or not isinstance(packages.get(""), dict) or "node_modules/vite" not in packages
            or len(packages) > 1500):
        raise ValueError(_INVALID)
    for key, item in packages.items():
        if not key:
            continue
        if (len(key) > 512 or not _PATH.fullmatch(key) or not isinstance(item, dict)
                or item.get("link") or not isinstance(item.get("resolved"), str)
                or len(item["resolved"]) > 1024 or not _URL.fullmatch(item["resolved"])
                or not isinstance(item.get("integrity"), str)
                or not re.fullmatch(r"sha512-[A-Za-z0-9+/]{86}==", item["integrity"])):
            raise ValueError(_INVALID)
    if not packages["node_modules/vite"]["resolved"].startswith("https://registry.npmjs.org/vite/-/vite-"):
        raise ValueError(_INVALID)
    return packages


def vite_plan(files: dict[str, bytes]) -> tuple[bool, str]:
    """Inspección local, sin contactar con Docker ni descargar paquetes."""
    try:
        count = len(_check(files)) - 1
        return True, (f"Vite · {count} entradas de npm. Se descargarán Node 22 y los paquetes necesarios. "
                      "Docker compilará la web sin red. La configuración y los complementos pueden ejecutar código.")
    except ValueError as exc:
        return False, str(exc)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise RuntimeError("El registro npm intentó redirigir la descarga.")


def _fetch(item, deadline):
    # La URL completa ya coincide con _URL. No se usa npm ni la configuración de npm del equipo.
    data = bytearray()
    with build_opener(_NoRedirect()).open(item["resolved"], timeout=12) as response:
        if response.status != 200:
            raise RuntimeError("No se pudo descargar un paquete de npm.")
        while True:
            if monotonic() >= deadline:
                raise TimeoutError
            chunk = response.read1(65536)
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > 24 * _MIB:
                raise RuntimeError("Un paquete de npm supera el límite de 24 MiB.")
    digest = base64.b64encode(hashlib.sha512(data).digest()).decode("ascii")
    if "sha512-" + digest != item["integrity"]:
        raise RuntimeError("La integridad de un paquete no coincide con package-lock.json.")
    return data


def _compatible(item, arch):
    for field, current in (("cpu", arch), ("os", "linux"), ("libc", "musl")):
        choices = item.get(field)
        if choices and isinstance(choices, list):
            if "!" + current in choices or (current not in choices and
                    all(isinstance(c, str) and not c.startswith("!") for c in choices)):
                return False
    return True


def _write(stream, name, data):
    key = name.encode("utf8")
    stream.write(_FRAME.pack(len(key), len(data)))
    stream.write(key)
    stream.write(data)


def _prepare(stream, files, packages, arch):
    # npm 10 lee la tabla "packages" de v2 y v3. Los paquetes compatibles apuntan
    # a copias verificadas en el tmpfs. El contenedor nunca necesita conectividad.
    items = [item for key, item in packages.items() if key and _compatible(item, arch)]
    deadline = monotonic() + 90
    total = 0
    with ThreadPoolExecutor(max_workers=6) as pool:
        for offset in range(0, len(items), 6):
            if monotonic() >= deadline:
                raise TimeoutError
            batch = items[offset:offset + 6]
            downloads = [pool.submit(_fetch, item, deadline) for item in batch]
            for i, task in enumerate(downloads):
                data = task.result()
                total += len(data)
                if total > 128 * _MIB:
                    raise RuntimeError("Los paquetes de npm superan el límite de 128 MiB.")
                path = f"bundles/{offset + i}.tgz"
                _write(stream, path, data)
                batch[i]["resolved"] = "file:///job/" + path
    for name, data in files.items():
        if name == "package-lock.json":
            data = json.dumps({"lockfileVersion": 3, "packages": packages}).encode()
        _write(stream, "app/" + name, data)
    _write(stream, "", b"")
    stream.seek(0)


# Protocolo de longitud y bytes en ambas direcciones. El código ajeno no
# proporciona argumentos al shell, nombres de archivos del equipo ni órdenes.
_RUNNER = r"""
const fs = require('node:fs'), path = require('node:path');
function read(size) {
  const b = Buffer.alloc(size);
  for (let i = 0; i < size;) {
    const n = fs.readSync(0, b, i, size - i);
    if (!n) process.exit(19);
    i += n;
  }
  return b;
}
function write(b) {
  for (let i = 0; i < b.length;) i += fs.writeSync(1, b, i, b.length - i);
}
while (true) {
  const h = read(6), n = h.readUInt16BE();
  if (!n) break;
  const name = read(n).toString();
  fs.mkdirSync(path.dirname(name), {recursive:true});
  fs.writeFileSync(name, read(h.readUInt32BE(2)), {flag:'wx'});
}
process.chdir('/job/app');
const run = (...args) => require('node:child_process').spawnSync(args[0], args.slice(1),
  {stdio:'ignore'}).status === 0;
if (!run('npm', 'ci', '--offline', '--ignore-scripts', '--no-audit', '--no-fund',
         '--cache=/job/cache')) process.exit(20);
if (!run(process.execPath, 'node_modules/vite/bin/vite.js', 'build', '--emptyOutDir',
         '--outDir', '/job/site')) process.exit(21);
function send(name) {
  const s = fs.lstatSync(name);
  if (s.isDirectory()) {
    for (const entry of fs.readdirSync(name)) send(path.join(name, entry));
    return;
  }
  if (!s.isFile() || s.size > 12582912) process.exit(22);
  const key = Buffer.from(name), bytes = fs.readFileSync(name), h = Buffer.alloc(6);
  h.writeUInt16BE(key.length); h.writeUInt32BE(bytes.length, 2);
  write(h); write(key); write(bytes);
}
if (!fs.lstatSync('/job/site').isDirectory()) process.exit(22);
process.chdir('/job/site');
send('.');
write(Buffer.alloc(6));
"""


def _read_site(stream):
    files = {}
    seen = set()
    total = 0
    while True:
        header = stream.read(_FRAME.size)
        if not header and not files:
            return {}  # Si la compilación falló, se informa según el código de salida.
        if len(header) != _FRAME.size:
            raise RuntimeError(_OUTPUT)
        n, size = _FRAME.unpack(header)
        if not n and not size and not stream.read(1):
            return files
        total += size
        if n > 2048 or size > 12 * _MIB or total > 48 * _MIB or len(files) >= 1500:
            raise RuntimeError(_OUTPUT)
        try:
            name = stream.read(n).decode("utf8")
        except UnicodeDecodeError:
            raise RuntimeError(_OUTPUT) from None
        key = unicodedata.normalize("NFC", name.casefold())
        if not safe_path(name) or key in seen:
            raise RuntimeError(_OUTPUT)
        seen.add(key)
        files[name] = stream.read(size)
        if len(files[name]) != size:
            raise RuntimeError(_OUTPUT)


def _image(docker):
    cmd = [docker, "image", "inspect", "--format={{.Architecture}}", _IMAGE]
    def arch():
        return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10)
    result = arch()
    if result.returncode:
        status = subprocess.run([docker, "pull", _IMAGE], stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=90)
        if status.returncode:
            raise RuntimeError(_DOCKER + " Comprueba también el acceso a Docker Hub.")
        result = arch()
    cpu = {b"amd64": "x64", b"arm64": "arm64"}.get(result.stdout.strip())
    if not cpu:
        raise RuntimeError("La prueba requiere Docker para Linux en x64 o ARM64.")
    return cpu


def _compile(docker, stream):
    name = "kowalski-" + secrets.token_hex(12)
    cmd = [docker, "run", "--rm", "-i", "--name", name, "--pull=never", "--init",
           "--network=none", "--read-only", "--user=1000:1000", "--cap-drop=ALL",
           "--security-opt=no-new-privileges", "--log-driver=none", "--pids-limit=128",
           "--cpus=2", "--memory=1g", "--memory-swap=1g", "--ulimit=nofile=1024:1024",
           "--ulimit=cpu=60:60", "--workdir=/job", "--env=HOME=/job",
           "--tmpfs=/tmp:rw,nosuid,nodev,noexec,size=64m,uid=1000,gid=1000",
           "--tmpfs=/job:rw,nosuid,nodev,exec,size=640m,uid=1000,gid=1000"]
    # Docker puede inyectar proxies con contraseñas desde la configuración del cliente.
    for var in ("http_proxy", "https_proxy", "ftp_proxy", "no_proxy", "all_proxy"):
        cmd.extend(["--env=" + var + "=", "--env=" + var.upper() + "="])
    # Plazo interno adicional por si Mark se cierra durante la compilación.
    cmd.extend(["--entrypoint=/bin/busybox", _IMAGE, "timeout", "-k", "3", "80", "node", "-e", _RUNNER])
    with subprocess.Popen(cmd, stdin=stream, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        timer = threading.Timer(90, process.kill)
        timer.start()
        try:
            result = _read_site(process.stdout)
            status = process.wait(timeout=5)
        finally:
            timer.cancel()
            if process.poll() is None:
                process.kill()
            if process.wait() != 0:
                subprocess.run([docker, "rm", "-f", name], timeout=10,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if status in (125, 126, 127):
        raise RuntimeError(_DOCKER)
    if status == 20:
        raise RuntimeError("npm no pudo instalar las versiones fijadas sin conexión ni scripts.")
    if status == 21:
        raise RuntimeError("Vite no pudo compilar el proyecto en el entorno aislado.")
    if status < 0 or status in (137, 143):
        raise RuntimeError("La compilación superó los recursos o el tiempo de prueba.")
    if status or not result.get("index.html"):
        raise RuntimeError(_OUTPUT)
    return result


def build_vite(files: dict[str, bytes]) -> dict[str, bytes]:
    """Ejecutar en un hilo de trabajo tras la confirmación. Devuelve archivos no fiables."""
    if not _INSTALL.acquire(False):
        raise RuntimeError("Ya hay otra compilación en curso. Inténtalo después.")
    try:
        packages = _check(files)
        docker = shutil.which("docker")
        if not docker:
            raise RuntimeError(_DOCKER)
        arch = _image(docker)
        with tempfile.TemporaryFile() as stream:
            _prepare(stream, files, packages, arch)
            return _compile(docker, stream)
    except (TimeoutError, subprocess.TimeoutExpired):
        raise RuntimeError("Se agotó el tiempo para descargar o compilar la prueba.") from None
    except (OSError, HTTPException):
        raise RuntimeError("No se pudo preparar la prueba. Revisa Docker, la conexión y el espacio disponible.") from None
    except (ValueError, RecursionError):
        raise RuntimeError("El proyecto o los archivos generados no son válidos para esta prueba.") from None
    finally:
        _INSTALL.release()
