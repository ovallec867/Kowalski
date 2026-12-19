"""Formularios para funciones simples. Solo el contenedor interpreta el archivo elegido."""
import io
import json
import keyword
import math
import re
import secrets
import shutil
import subprocess
import threading
import tokenize

_IMAGE = "python:3.13-alpine@sha256:2dafa4c95926379dcc636436837cce19e084c7c42cf65f141e011529febca06e"
_DOCKER = "Para probar esta función, instala o inicia Docker con contenedores Linux."
_BUSY = threading.BoundedSemaphore(1)
_LIMIT = 16 * 1024
_TIMEOUT = 10
_IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")
_TYPES = {"str", "int", "float", "bool"}


def _identifier(name):
    return _IDENTIFIER.fullmatch(name) and not keyword.iskeyword(name)


def _signature(module, words):
    """Solo def nombre(a: int, ...) seguido de un retorno sencillo opcional."""
    if len(words) < 5 or words[0] != "def" or not _identifier(words[1]) or words[2] != "(":
        return None
    params = []
    i = 3
    while i < len(words) and words[i] != ")":
        if i + 3 >= len(words) or len(params) >= 8:
            return None
        name, colon, kind = words[i:i+3]
        if (not _identifier(name) or colon != ":" or kind not in _TYPES
                or any(p["name"] == name for p in params)):
            return None
        params.append(dict(name=name, type=kind))
        i += 3
        if words[i] == ",":
            i += 1
        elif words[i] != ")":
            return None
    if i + 1 >= len(words):
        return None
    if words[i+1] == "->" and i + 3 < len(words) and words[i+2] in _TYPES | {"None"}:
        i += 2
    if words[i+1] == ":":
        return dict(name=f"{module}.{words[1]}", params=params)


def _discover(module, content):
    # Tokenizar texto ya decodificado evita ejecutar codecs del archivo, interpretar
    # expresiones de anotaciones o confundir ejemplos en docstrings con funciones.
    found, words, decorated = [], [], False
    source = content.decode("utf-8-sig")
    for item in tokenize.generate_tokens(io.StringIO(source).readline):
        if item.type in (tokenize.INDENT, tokenize.DEDENT, tokenize.NL, tokenize.COMMENT):
            continue
        if item.type == tokenize.NEWLINE:
            if not decorated and (signature := _signature(module, words)):
                found.append(signature)
            decorated = words[:1] == ["@"]
            words = []
        elif len(words) < 48:
            if not words and item.start[1]:
                words.append("")  # Método o definición anidada.
            words.append(item.string)
    return found


def forms(files: dict[str, bytes]) -> list[dict]:
    """Inspección sin red, imports de terceros, compilación ni ejecución de Python."""
    found, seen, duplicates = [], set(), set()
    remaining, budget = 48, 256 * 1024
    for path, content in files.items():
        if not remaining or len(found) >= 24:
            break
        if not isinstance(path, str) or not path.endswith(".py") or not _identifier(path[:-3]):
            continue
        if path in ("setup.py", "conftest.py") or path.startswith("test_"):
            continue
        if not isinstance(content, bytes) or len(content) > min(32768, budget) or b"\x00" in content:
            continue
        remaining -= 1
        budget -= len(content)
        try:
            items = _discover(path[:-3], content)
        except (UnicodeError, tokenize.TokenError, SyntaxError, RecursionError):
            continue
        for item in items:
            name = item["name"]
            if name in seen:
                duplicates.add(name)
            elif len(found) < 24:
                seen.add(name)
                found.append(item)
    return [item for item in found if item["name"] not in duplicates]


def _value(param, raw):
    kind = param["type"]
    if isinstance(raw, str) and len(raw) <= 2048:
        if kind == "str":
            return raw
        raw = raw.strip()
        if kind == "bool":
            if raw.lower() in ("true", "1", "sí", "si"):
                return True
            if raw.lower() in ("false", "0", "no"):
                return False
        if kind == "int" and re.fullmatch(r"[+-]?[0-9]{1,18}", raw):
            return int(raw)
        if kind == "float" and re.fullmatch(r"[+-]?(?:[0-9]+(?:[.,][0-9]*)?|[.,][0-9]+)(?:[eE][+-]?[0-9]+)?", raw):
            number = float(raw.replace(",", "."))
            if math.isfinite(number):
                return number
    raise ValueError(f"Revisa el campo {param['name']} ({kind}). Máximo 2048 caracteres.")


# Este programa es fijo. Solo recibe datos por la entrada estándar, sin rutas,
# opciones, variables de entorno ni órdenes del sistema elegidas por el proyecto.
_DRIVER = """
import contextlib, json, os, runpy, sys
os.environ.clear()
source, function, args = json.load(sys.stdin)
path = '/tmp/proyecto.py'
with open(path, 'xb') as file:
    file.write(source.encode('utf-8'))
with open(os.devnull, 'w') as null, contextlib.redirect_stdout(null):
    namespace = runpy.run_path(path)
    result = namespace[function](**args)
    text = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, allow_nan=False)
sys.stdout.write(text)
"""


def _run(docker, payload):
    name = "kowalski-py-" + secrets.token_hex(12)
    command = [docker, "create", "--rm", "-i", "--name", name, "--pull=missing", "--network=none",
               "--user=65534:65534", "--security-opt=no-new-privileges", "--cap-drop=ALL",
               "--read-only", "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=24m,uid=65534,gid=65534",
               "--memory=128m", "--memory-swap=128m", "--pids-limit=32", "--cpus=.5",
               "--ulimit=cpu=4:4", "--ulimit=nofile=64:64", "--ulimit=core=0:0", "--log-driver=none"]
    # Docker puede inyectar proxies con credenciales desde la configuración del cliente.
    for var in ("http_proxy", "https_proxy", "ftp_proxy", "no_proxy", "all_proxy"):
        command.extend(["--env=" + var + "=", "--env=" + var.upper() + "="])
    # El límite interno sigue activo aunque se cierre Mark durante la prueba.
    command.extend(["--entrypoint=/bin/busybox", _IMAGE, "timeout", "-k", "2", "10",
                    "python", "-I", "-S", "-B", "-c", _DRIVER])
    # Esperar a la creación antes de iniciar el reloj. Si se interrumpe «docker run»
    # mientras crea el contenedor, el borrado puede llegar antes que la creación.
    silent = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    status = None
    try:
        if subprocess.run(command, timeout=70, **silent).returncode:
            raise RuntimeError(_DOCKER + " Comprueba también el acceso a Docker Hub.")
        status, output = _start(docker, name, payload)
    finally:
        if status != 0:
            subprocess.run([docker, "rm", "-f", name], timeout=5, **silent)
    if status in (125, 126, 127):
        raise RuntimeError(_DOCKER)
    if status < 0 or status in (137, 143):
        raise RuntimeError("La función superó el tiempo o los recursos de la prueba.")
    if status:
        raise RuntimeError("La función falló. Revisa los valores y si requiere paquetes externos.")
    return output.decode("utf-8", "replace") or "(Resultado vacío)"


def _start(docker, name, payload):
    with subprocess.Popen([docker, "start", "-ai", name], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        timer = threading.Timer(_TIMEOUT, process.kill)
        timer.start()
        try:
            process.stdin.write(payload)
            process.stdin.close()
            # No confiar en el código del contenedor para limitar la salida.
            output = process.stdout.read(_LIMIT + 1)
            if len(output) > _LIMIT:
                raise RuntimeError("El resultado supera el límite de 16 KiB.")
            return process.wait(timeout=2), output
        finally:
            timer.cancel()
            if process.poll() is None:
                process.kill()


def invoke(files: dict[str, bytes], name: str, args: dict) -> str:
    """Ejecutar solo tras confirmación, en un hilo de trabajo. La salida es texto no fiable."""
    form = next((f for f in forms(files) if f["name"] == name), None)
    if not form or not isinstance(args, dict) or args.keys() != {p["name"] for p in form["params"]}:
        raise ValueError("Elige una función disponible y completa sus campos.")
    values = {p["name"]: _value(p, args[p["name"]]) for p in form["params"]}
    module, function = name.split(".")
    source = files[module + ".py"].decode("utf-8-sig")
    payload = json.dumps([source, function, values], allow_nan=False).encode()
    if not _BUSY.acquire(False):
        raise RuntimeError("Ya hay una función en ejecución. Espera a que termine.")
    try:
        docker = shutil.which("docker")
        if not docker:
            raise RuntimeError(_DOCKER)
        return _run(docker, payload)
    except subprocess.TimeoutExpired:
        raise RuntimeError("Se agotó el tiempo para preparar o ejecutar la prueba.") from None
    except OSError:
        raise RuntimeError(_DOCKER) from None
    finally:
        _BUSY.release()
