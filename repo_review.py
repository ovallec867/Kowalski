"""Descarga y revisión local de instantáneas públicas. Nunca se extrae el ZIP al equipo."""
from collections import Counter
from http.client import HTTPException
import io
import json
import re
import stat
import time
import unicodedata
import urllib.error
import urllib.request
import zipfile
import zlib

import safe_http


MAX_ZIP = 26 * 1024**2
MAX_SIZE = 64 * 1024**2
MAX_FILE = 16 * 1024**2
MAX_FILES = 5000
LINK = re.compile(r"(?:https://)?(?:www\.)?github\.com/([a-z0-9][a-z0-9-]{0,38})/([\w.-]{1,104})/?", re.I | re.ASCII)


class Blocked(ValueError):
    """No se autoriza instalar ni abrir la instantánea."""


def canonical(url):
    match = isinstance(url, str) and LINK.fullmatch(url.strip())
    if not match:
        raise ValueError("Pega el enlace público completo, por ejemplo https://github.com/usuario/proyecto.")
    owner, name = match.groups()
    name = re.sub(r"\.git$", "", name, flags=re.I)
    if not name.strip(".") or len(name) > 100 or owner.endswith("-"):
        raise ValueError("Revisa el nombre del propietario y del repositorio.")
    return f"https://github.com/{owner}/{name}"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def download(url):
    name = canonical(url).removeprefix("https://github.com/")
    source = f"https://codeload.github.com/{name}/zip/HEAD"
    deadline = time.monotonic() + 60
    buf = io.BytesIO()
    try:
        with urllib.request.build_opener(_NoRedirect).open(source, timeout=12) as response:
            if response.status != 200:
                raise RuntimeError("GitHub no devolvió una copia del proyecto.")
            while chunk := response.read1(128 * 1024):
                if time.monotonic() > deadline:
                    raise TimeoutError
                if buf.tell() + len(chunk) > MAX_ZIP:
                    raise Blocked("El ZIP supera el límite de 26 MiB.")
                buf.write(chunk)
    except urllib.error.HTTPError as exc:
        exc.close()
        raise RuntimeError("No pude descargar el proyecto. Comprueba el enlace y que sea público.") from None
    except (OSError, EOFError, urllib.error.URLError):
        raise RuntimeError("No pude conectar con GitHub. Revisa tu conexión y vuelve a intentarlo.") from None
    return buf.getvalue()


def homepage(url):
    """Consulta GitHub únicamente. El sitio externo requiere un clic independiente."""
    name = canonical(url).removeprefix("https://github.com/")
    request = urllib.request.Request("https://api.github.com/repos/" + name,
                                     headers={"Accept": "application/vnd.github+json", "User-Agent": "Kowalski"})
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=8) as response:
            body = response.read(256 * 1024 + 1)
            if len(body) > 256 * 1024:
                raise ValueError
            info = json.loads(body)
            if not isinstance(info, dict):
                raise ValueError
    except (OSError, HTTPException, ValueError, RecursionError):
        raise RuntimeError("GitHub no pudo confirmar la página. Inténtalo más tarde.") from None
    link = info.get("homepage")
    if isinstance(link, str) and re.fullmatch(r"https://(?:[a-z0-9-]+\.)+[a-z]{2,63}(?:/[a-z0-9_./~-]*)?", link, re.I):
        if not link.split("/")[2].lower().endswith((".local", ".internal", ".localhost")):
            return safe_http.validate_url(link)
    if info.get("has_pages") is True:
        owner, repo = name.split("/")
        base = f"https://{owner}.github.io/"
        return base if repo.lower() == owner.lower()+".github.io" else base+repo+"/"
    return ""


def safe_path(path):
    # También evita nombres de dispositivo, rutas de Windows y controles bidireccionales.
    return bool(path and len(path) < 500 and not re.search(r'[\\:\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]', path)
                and all(p and not p.endswith((" ", ".")) and p.casefold() != ".git"
                        and not re.fullmatch(r"(?:aux|prn|con|nul|com\d|lpt\d)(?:\..*)?", p, re.I)
                        for p in path.split("/")))


def unpack(blob):
    if len(blob) > MAX_ZIP:
        raise Blocked("El ZIP supera el límite de 26 MiB.")
    files, paths, root, total = {}, set(), None, 0
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            if len(archive.filelist) > MAX_FILES:
                raise Blocked("El proyecto supera las 5.000 entradas.")
            for entry in archive.infolist():
                path = entry.orig_filename.removesuffix("/")
                mode = stat.S_IFMT(entry.external_attr >> 16)
                if (not safe_path(path) or entry.flag_bits & 1 or
                        entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                        or mode not in (0, stat.S_IFDIR if entry.is_dir() else stat.S_IFREG)):
                    raise Blocked("Se detectó una ruta insegura, enlace o archivo especial.")
                folder, _, name = path.partition("/")
                root = root or folder
                key = unicodedata.normalize("NFC", path.casefold())
                if root != folder or key in paths or (not name and not entry.is_dir()):
                    raise Blocked("La estructura contiene rutas duplicadas o ambiguas.")
                paths.add(key)
                if entry.is_dir():
                    continue
                total += entry.file_size
                if entry.file_size > MAX_FILE or total > MAX_SIZE:
                    raise Blocked("El proyecto supera los límites de 16 MiB por archivo o 64 MiB en total.")
                files[name] = archive.read(entry)
    except (zipfile.BadZipFile, UnicodeError, EOFError, zlib.error, NotImplementedError):
        raise Blocked("La copia recibida está dañada o usa un formato no compatible.") from None
    if not files:
        raise Blocked("El repositorio está vacío.")
    return files


def _words(text):
    plain = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z0-9]+", plain)


# Tema, vocabulario de la especialidad y modelo editable para crear un agente.
TOPICS = [
    ("edición de vídeo", "video videos reels ffmpeg moviepy audiovisual montaje premiere davinci", "Cine"),
    ("marketing", "marketing seo crm leads campaigns ventas publicidad anuncios ads conversion embudo", "Nora"),
    ("seguridad defensiva", "security cybersecurity ciberseguridad defensa seguridad defensiva antivirus", "Escudo"),
    ("finanzas", "finance investing accounting fintech contabilidad finanzas presupuesto", "Saldo"),
    ("música y audio", "musica music audio podcast sound tracks canciones midi", "Aria"),
    ("análisis de datos", "dataset pandas estadistica analytics analitica datasets", "Delta"),
    ("imágenes", "imagenes imagen photography fotografia vision images photos", "Luz"),
    ("productividad", "obsidian productivity notes calendar tareas calendario notas", "Atlas"),
    ("programación", "programacion desarrollo python javascript typescript html software codigo developer", "Pixel"),
]


def classify(name, files):
    readme = next((v[:10000].decode("utf8", "ignore") for k, v in files.items()
                   if k.lower() in ("readme", "readme.md", "readme.rst", "readme.txt")), "")
    words = Counter(_words(readme))
    for word in _words(name.split("/")[-1]):
        words[word] += 8
    scores = [sum(min(words[word], 8) for word in tokens.split()) for _, tokens, _ in TOPICS]
    if max(scores) == 0:
        return "programación" if any(f.endswith((".py", ".js", ".ts", ".html")) for f in files) else ""
    return TOPICS[scores.index(max(scores))][0]


def recommend(topic, agents):
    _, vocabulary, name = next((row for row in TOPICS if row[0] == topic), ("", "", "Atlas"))
    tokens = set(vocabulary.split())
    focus = topic or "proyectos de software"
    names = {"".join(_words(a["name"])) for a in agents}
    if name.lower() in names:
        name += str(next(i for i in range(2, len(names)+3) if name.lower()+str(i) not in names))
    suggestion = dict(name=name, role=f"Especialista en {focus}",
                      description=f"Ayuda con {focus}. Explica las herramientas del proyecto, sus límites y cómo probarlas de forma segura.")
    def score(a):
        role = set(_words(a["role"]+" "+a["name"]))
        details = set(_words(a["description"]))
        specific = bool(topic) and set(_words(topic)) <= role
        return 6 * specific + 3 * len(role & tokens) + len(details & tokens)
    candidates = [a for a in agents if a["id"] != "mark" and score(a)]
    best = max(candidates, key=score) if candidates else None
    return dict(recommended=best["id"] if best else "", suggestion=suggestion,
                reason=f"El proyecto parece de {focus} y coincide con su perfil." if best else "")


def reviewer(agents):
    key = recommend("seguridad defensiva", agents)["recommended"]
    return next((a for a in agents if a["id"] == key), None)


def _needs_build(files):
    try:
        manifest = json.loads(files["package.json"].decode("utf-8-sig"))
        packages = {**manifest.get("dependencies", {}), **manifest.get("devDependencies", {})}
        return bool({"vite", "webpack", "react-scripts", "next", "nuxt", "parcel", "@angular/core"} & packages.keys()
                    or "build" in manifest.get("scripts", {}))
    except (ValueError, AttributeError, TypeError, RecursionError):
        return True


def inspect(name, files):
    from repo_runtime import vite_plan
    findings = []

    def add(level, text):
        findings.append(dict(level=level, text=text))

    reasons = set()
    binary = hooks = remote = False
    for path, body in files.items():
        basename = path.rsplit("/", 1)[-1].lower()
        if basename in (".env", ".env.local", ".env.production", "id_rsa", "id_ed25519") or basename.endswith((".p12", ".pfx")):
            reasons.add("Posibles credenciales dentro de la copia.")
        if (basename.endswith((".exe", ".dll", ".so", ".dylib", ".msi", ".apk", ".appimage"))
                or body.startswith((b"MZ", b"\x7fELF"))):
            binary = True
        if b"\x00" in body[:1024]:
            continue
        if re.search(rb"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----", body):
            reasons.add("Se detectó una posible clave privada.")
        if basename.endswith((".sh", ".bat", ".cmd", ".ps1", ".js", ".py", ".mjs", ".cjs")) or basename == "package.json":
            if re.search(rb"\b(?:curl|wget|iwr|invoke-webrequest)\b[^\r\n|]{0,500}\|\s*(?:sh|bash|iex|powershell)\b", body, re.I):
                reasons.add("Hay instrucciones para descargar código y ejecutarlo directamente.")
            if re.search(rb"\b(?:eval|exec|os\.system|subprocess\.run|child_process)\b", body):
                hooks = True
        if basename == "package.json" and re.search(rb'"(?:preinstall|install|postinstall|prepare)"\s*:', body):
            hooks = True
        if basename.endswith((".html", ".js", ".css")) and re.search(rb"https?://", body):
            remote = True
    for reason in sorted(reasons):
        add("danger", reason)
    if binary:
        add("warning", "Incluye binarios precompilados. Solo se permite explorar la copia como texto.")
    if hooks:
        add("warning", "Hay indicios de ejecución dinámica, subprocesos o scripts de instalación. Revisa el código.")
    if remote:
        add("warning", "Hay referencias web. Los servicios y recursos externos pueden no funcionar en la vista restringida.")
    topic = classify(name, files)
    kind, entry = "guide", ""
    if not reasons and not binary:
        candidates = sorted((f for f in files if f.lower().split("/")[-1] == "index.html"
                             and not any(p.startswith(".") or p in ("node_modules", "test", "tests") for p in f.split("/"))),
                            key=lambda x:(x.count("/"), len(x), x))
        if "package.json" in files:
            eligible, detail = vite_plan(files)
            if eligible:
                kind = "vite"
                add("info", detail)
            elif _needs_build(files):
                add("warning", detail)
                candidates = [f for f in candidates if f in ("dist/index.html", "build/index.html", "docs/index.html")]
        if kind == "guide" and candidates:
            entry = candidates[0]
            if not re.search(rb'\bsrc\s*=\s*["\x27][^"\x27]{1,400}\.(?:ts|tsx|jsx|vue)["\x27]', files[entry], re.I):
                kind = "static"
                add("info", f"Página detectada en {entry}. Solo se abrirán los recursos estáticos.")
    if kind == "static" and "package.json" in files:
        add("info", "Se usará el HTML existente sin instalar dependencias de npm.")
    if kind == "guide" and not reasons:
        add("info", "Generaré una página local para consultar el contenido y los ejemplos disponibles.")
    return dict(kind=kind, entry=entry, topic=topic, findings=findings, files=len(files),
                bytes=sum(map(len, files.values())), stage="blocked" if reasons else "ready",
                summary=("Tema probable · " + topic.capitalize()) if topic else "Proyecto de GitHub",
                message="Se descartó la copia por seguridad." if reasons else "", binary=binary)
