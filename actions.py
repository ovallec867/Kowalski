"""Acciones de Mark. plan() solo prepara una propuesta, execute() requiere aprobación previa."""

import ctypes
import hashlib
import http.client
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unicodedata
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, urlsplit

SITES = {
    "youtube": "https://www.youtube.com/",
    "youtube music": "https://music.youtube.com/",
    "google": "https://www.google.com/",
    "gmail": "https://mail.google.com/",
    "google drive": "https://drive.google.com/",
    "google calendar": "https://calendar.google.com/",
    "google maps": "https://maps.google.com/",
    "google docs": "https://docs.google.com/",
    "google sheets": "https://sheets.google.com/",
    "google meet": "https://meet.google.com/",
    "github": "https://github.com/",
    "wikipedia": "https://es.wikipedia.org/",
    "spotify": "https://open.spotify.com/",
    "whatsapp web": "https://web.whatsapp.com/",
    "canva": "https://www.canva.com/",
    "twitch": "https://www.twitch.tv/",
}
SEARCH = {
    "youtube": "https://www.youtube.com/results?search_query=",
    "google": "https://www.google.com/search?q=",
    "github": "https://github.com/search?q=",
    "google maps": "https://www.google.com/maps/search/?api=1&query=",
}

# Display name, executable names for Linux, macOS bundle, Windows path(s).
APPS = {
    "vs code": ("VS Code", ("code", "codium"), "Visual Studio Code",
                ("LOCALAPPDATA/Programs/Microsoft VS Code/Code.exe",
                 "ProgramFiles/Microsoft VS Code/Code.exe")),
    "steam": ("Steam", ("steam",), "Steam", ("ProgramFiles(x86)/Steam/steam.exe",)),
    "obsidian": ("Obsidian", ("obsidian",), "Obsidian",
                 ("LOCALAPPDATA/Programs/obsidian/Obsidian.exe",)),
    "vlc": ("VLC", ("vlc",), "VLC", ("ProgramFiles/VideoLAN/VLC/vlc.exe",)),
    "kdenlive": ("Kdenlive", ("kdenlive",), "Kdenlive", ("ProgramFiles/kdenlive/bin/kdenlive.exe",)),
    "calculadora": ("Calculadora", ("gnome-calculator", "kcalc", "galculator", "xcalc"),
                    "Calculator", ("SystemRoot/System32/calc.exe",)),
    "editor": ("Editor de texto", ("gedit", "kate", "mousepad", "xed", "leafpad"),
               "TextEdit", ("SystemRoot/System32/notepad.exe",)),
}
ALIASES = {
    "visual studio code": "vs code", "visual": "vs code", "vscode": "vs code",
    "visual code": "vs code", "code": "vs code", "bloc de notas": "editor",
    "editor de texto": "editor", "notepad": "editor", "drive": "google drive",
    "maps": "google maps", "mapas": "google maps", "calendario": "google calendar",
    "you tube": "youtube", "navegador": "google", "calculadora de windows": "calculadora",
}

_TEXT = {".txt", ".md"}
_CLIPS = {".mp4": "mov", ".mov": "mov", ".webm": "matroska", ".mkv": "matroska"}
_IMAGES = {".png": "png_pipe", ".jpg": "jpeg_pipe", ".jpeg": "jpeg_pipe"}
_MAX_TEXT = 16_384
_MAX_VIDEO = 512 * 1024 * 1024
_NAME = r'\w[\w. ()-]{0,110}?\.[a-zA-Z0-9]{1,12}'
_EDIT_LOCK = threading.Lock()


def _normalize(value):
    return " ".join(value.casefold().split()).rstrip(".!?")


def _regular(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Solo puedo usar archivos normales sin enlaces.")
    return info


def _file(folder, name, extensions=None):
    if not re.fullmatch(_NAME, name) or re.match(
        r"(?i)^(con|nul|aux|prn|com[0-9¹²³]|lpt[0-9¹²³]) *\.", name
    ):
        raise ValueError("Usa un nombre de archivo sencillo con extensión, sin rutas.")
    path = folder / name
    if extensions and path.suffix.lower() not in extensions:
        raise ValueError("Formatos admitidos para esta acción: " + ", ".join(sorted(extensions)))
    return path


def _existing(path, limit=None):
    try:
        info = _regular(path)
    except FileNotFoundError:
        raise ValueError(f"No veo «{path.name}» en la carpeta de trabajo.") from None
    if limit and info.st_size > limit:
        raise ValueError(f"«{path.name}» supera el límite de {limit // 1024} KiB.")
    return f"{info.st_dev}:{info.st_ino}:{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}"


def _new_file(path):
    if os.path.lexists(path):
        raise ValueError(f"Ya existe «{path.name}». Usa otro nombre.")


def _search(engine, query):
    engine = _normalize(engine)
    query = query.strip()
    if not query or len(query) > 500:
        raise ValueError("La búsqueda debe tener entre 1 y 500 caracteres.")
    url = SEARCH[engine] + quote_plus(query)
    name = {"youtube": "YouTube", "github": "GitHub"}.get(engine, engine.title())
    return dict(action="open", target=url, summary=f"Buscar «{query}» en {name}.")


_YOUTUBE_WATCH = "https://www.youtube.com/watch?v="
_VIDEO_ID = r"[a-zA-Z0-9_-]{11}"
_WATCH = re.compile(re.escape(_YOUTUBE_WATCH) + rf"({_VIDEO_ID})(?:&t=([0-9]{{1,8}})s)?")
_PUT = r"(?:pon|p[oó]nme|coloca|col[oó]came)"
_PLAY = rf"(?:abre|abrir|[aá]breme|{_PUT}|reproduce|reproducir|ver|mu[eé]strame|busca y reproduce)"
_YOUTUBE_FIRST = rf"{_PLAY} you ?tube[,:.]? (?:y )?"
_VIDEO = r"(?:(?:el|un|este) )?v[ií]deo(?: de)? "
_SONG = r"(?:(?:la|una) )?canci[oó]n"
_OTHER_MEDIA = re.compile(
    r"^(?:de nuevo|otra vez|(?:(?:la|el|mi|un|una) )?(?:m[uú]sica|canci[oó]n|v[ií]deo|anterior|siguiente)|"
    r"lo [uú]ltimo|esto|eso|en pausa)$|"
    r"^(?:(?:el|la|los|las|mis?|este|esta|un|una) )?(?:archivo|grabaci[oó]n|error|fallo|mensaje|problema|"
    r"texto|instrucci[oó]n|pantalla|nota|tarea|audio|lista|enlace)s?\b|"
    r"\b(?:spotify|vlc|apple music|you ?tube|deezer|soundcloud)\b| en (?:google(?: maps)?|github)$", re.I)
_NOT_A_TITLE = re.compile(
    r"://|\\|(?:^| )(?:\.{0,2}/|www\.|\S+@\S+|[\w.-]+\.[a-z][a-z0-9]{1,15}(?:$|[/ ?#]))"
    r"|(?:^| y |, )(?:abre|borra|elimina|ejecuta|descarga|instala|mueve|lee|guarda|env[ií]a|"
    r"busca|crea|escribe|apaga|cierra|cancela)\b", re.I)


def _youtube_link(text):
    # Only keep a validated ID and start time. Never open the pasted URL verbatim.
    link = re.fullmatch(
        rf"(?:{_PLAY} (?:{_VIDEO}(?:you ?tube )?)?)?"
        r"((?:https?://)?(?:(?:(?:www|m|music)\.)?youtube\.com|youtu\.be)/\S+)", text, re.I)
    if not link:
        return None
    raw = link[1].rstrip(".,;!)")
    url = urlsplit(raw if "://" in raw else "https://" + raw)
    query = parse_qs(url.query)
    if url.hostname == "youtu.be":
        video = url.path[1:].removesuffix("/")
    elif url.path == "/watch" and len(query.get("v", [])) == 1:
        video = query["v"][0]
    elif match := re.fullmatch(r"/(?:shorts|live|embed)/([^/]+)/?", url.path):
        video = match[1]
    else:
        video = ""
    if not re.fullmatch(_VIDEO_ID, video):
        raise ValueError("Pega el enlace de un video de YouTube o pide «Pon jazz en YouTube».")
    target = _YOUTUBE_WATCH + video
    start = (query.get("t") or query.get("start") or parse_qs(url.fragment).get("t") or [""])[0]
    time = re.fullmatch(r"(?:([0-9]{1,4})h)?(?:([0-9]{1,4})m)?(?:([0-9]{1,7})s?)?", start)
    if time:
        hours, minutes, seconds = map(int, time.groups("0"))
        if offset := hours * 3600 + minutes * 60 + seconds:
            target += f"&t={offset}s"
    return dict(action="open", target=target, summary=f"Abrir este video en YouTube: {target}")


def _youtube_title(text):
    if not text.isprintable():
        return None
    line = re.sub(r",? (?:por favor|porfa)$", "", " ".join(text.split()).rstrip(".!?"), flags=re.I)
    match = re.fullmatch(rf"(?:{_PLAY} en you ?tube|{_YOUTUBE_FIRST}{_PLAY})[,:]? (.+)", line, re.I)
    if not match:
        match = re.fullmatch(rf"{_PLAY} {_VIDEO}you ?tube (?:de |sobre )?(.+)", line, re.I)
    if not match:
        match = re.fullmatch(rf"{_PLAY} (.+?) en you ?tube", line, re.I)
    explicit = bool(match)
    if not explicit:
        # Sin un servicio explícito, reservar la reproducción local y las otras aplicaciones.
        match = re.fullmatch(rf"(?:{_PUT} (?=(?:{_SONG}|(?:la )?m[uú]sica) )|reproduce )(.+)", line, re.I)
        if not match or _OTHER_MEDIA.search(match[1]):
            return None
    query = re.sub(rf"^(?:{_VIDEO}|{_SONG} (?:de )?)", "", match[1], flags=re.I).strip()
    query = re.sub(r",? la canci[oó]n$", "", query, flags=re.I).strip()
    if _NOT_A_TITLE.search(query):
        if explicit:
            raise ValueError("Usa solo el título o pega directamente el enlace de YouTube.")
        return None
    search = _search("youtube", query)
    return dict(action="youtube", target=search["target"],
                summary=f"Buscar «{query}» en YouTube y abrir el primer video disponible. "
                        "Si no lo identifico, podrás elegirlo en los resultados.")


def _first_video(search):
    # Called only after approval. Do not send cookies, follow redirects or run page scripts.
    conn = None
    try:
        conn = http.client.HTTPSConnection("www.youtube.com", timeout=5)
        conn.request("GET", search.removeprefix("https://www.youtube.com"),
                     headers={"Accept": "text/html", "Accept-Language": "es"})
        with conn.getresponse() as response:
            page = response.read(2 * 1024 * 1024) if response.status == 200 else b""
    except (OSError, http.client.HTTPException):
        page = b""
    finally:
        if conn is not None:
            conn.close()
    first = re.search(rb'"videoRenderer"\s*:\s*\{\s*"videoId"\s*:\s*"([a-zA-Z0-9_-]{11})"', page)
    return first[1].decode("ascii") if first else ""


def is_youtube_media(proposal) -> bool:
    """Distinguir vídeos de la portada y las búsquedas, sin consultar YouTube."""
    if not isinstance(proposal, dict):
        return False
    target = proposal.get("target")
    return proposal.get("action") == "youtube" or (
        proposal.get("action") == "open" and isinstance(target, str) and bool(_WATCH.fullmatch(target)))


def _resolve_youtube(proposal):
    target = proposal["target"]
    if direct := _WATCH.fullmatch(target):
        return dict(videoId=direct[1], start=int(direct[2] or 0), title="Vídeo de YouTube", url=target)
    query = parse_qs(urlsplit(target).query)["search_query"][0]
    video = _first_video(target)
    return dict(videoId=video, start=0, title=query, url=_YOUTUBE_WATCH + video if video else target)


def youtube_media(proposal) -> dict | None:
    """Resolver una propuesta aprobada para el reproductor, sin abrir otra ventana."""
    if not is_youtube_media(proposal):
        return None
    current = _validated(proposal, proposal.get("folder"))
    return _resolve_youtube(current)


def _parse(text, folder):
    m = re.fullmatch(r"(?:mueve|lleva) (?:el )?(?:cursor|rat[oó]n|puntero|mouse) a "
                     r"([0-9]{1,5})(?: *, *| +)([0-9]{1,5})\.?", text, re.I)
    if m:
        x, y = map(int, m.groups())
        _bounds(x, y, 32768, 32768)
        return dict(action="move", x=x, y=y,
                    summary=f"Mover el cursor al punto ({x}, {y}) desde la esquina superior izquierda, sin pulsar.")

    search_sites = r"(youtube|google maps|google|github)"
    m = re.fullmatch(r"(?:(?:busca|buscar|búscame)(?: en)?|investiga en) " + search_sites + r" (.+)", text, re.I)
    if not m:
        m = re.fullmatch(r"abre " + search_sites + r" y busca (.+)", text, re.I)
    if m:
        return _search(*m.groups())
    if m := re.fullmatch(_YOUTUBE_FIRST + r"busca (.+)", text, re.I):
        return _search("youtube", m[1])
    if re.fullmatch(_PUT + r" you ?tube[.!?]?", text, re.I):
        return dict(action="open", target=SITES["youtube"], summary=f"Abrir {SITES['youtube']}")
    if video := _youtube_link(text) or _youtube_title(text):
        return video
    m = re.fullmatch(r"(?:busca|buscar|pon) (.+) en " + search_sites, text, re.I)
    if m:
        return _search(m[2], m[1])

    m = re.fullmatch(r"(?:abre|abrir|inicia|lanza|ábreme|ve a) (?:(?:el|la) )?(.+)", text, re.I)
    if m:
        target = _normalize(m[1])
        target = ALIASES.get(target, target)
        if target in SITES:
            return dict(action="open", target=SITES[target], summary=f"Abrir {SITES[target]}")
        if target in APPS:
            return dict(action="app", app=target, summary=f"Abrir {APPS[target][0]}.")
        if target in {"mi carpeta", "carpeta", "carpeta de trabajo", "mis archivos"}:
            return dict(action="open", target=str(folder), summary=f"Abrir la carpeta {folder}.")
        edit = re.fullmatch(r"(.+) en (vs code|visual studio code|vscode|editor)", m[1], re.I)
        if edit:
            path = _file(folder, edit[1], _TEXT)
            app = ALIASES.get(edit[2].lower(), edit[2].lower())
            return dict(action="app", app=app, name=path.name, version=_existing(path),
                        summary=f"Abrir {path.name} en {APPS[app][0]}.")

    if _normalize(text) in {"lista mis archivos", "lista los archivos", "lista archivos",
                             "muestra mis archivos", "ver archivos", "qué archivos tengo"}:
        return dict(action="list", summary=f"Mostrar hasta 100 nombres de archivo de {folder}.")

    m = re.fullmatch(r"(?:lee|leer|muéstrame) (?:el archivo )?(" + _NAME + ")", text, re.I)
    if m:
        path = _file(folder, m[1], _TEXT)
        return dict(action="read", name=path.name, version=_existing(path, _MAX_TEXT),
                    summary=f"Mostrar el contenido de {path.name} en el chat.")

    m = re.fullmatch(r"verifica (.+) con sha-?256 ([0-9a-f]{64})", text, re.I)
    if m:
        path = _file(folder, m[1])
        return dict(action="hash", name=path.name, version=_existing(path), expected=m[2].lower(),
                    summary=f"Comparar el SHA-256 de {path.name} con {m[2]}.")

    m = re.fullmatch(r"(?:calcula (?:el )?)?(?:hash|sha-?256)(?: de)? (.+)", text, re.I)
    if m:
        path = _file(folder, m[1])
        return dict(action="hash", name=path.name, version=_existing(path),
                    summary=f"Calcular el SHA-256 de {path.name}.")

    m = re.fullmatch(r"(?:crea|escribe) (?:(?:un |el )?archivo )?"
                     r"(?!(?:un |el )?archivo )(" + _NAME + ")(?: con |: +)(.+)", text, re.I | re.S)
    if m:
        path = _file(folder, m[1], _TEXT)
        _new_file(path)
        return dict(action="create", name=path.name, content=m[2],
                    summary=f"Crear {path.name} con el texto «{m[2]}».")

    m = re.fullmatch(r"(?:añade|agrega|añadir) a (.+?): *(.+)", text, re.I | re.S)
    replace = re.fullmatch(r"(?:reemplaza|cambia) en (.+?): *(.+?) por (.+)", text, re.I | re.S)
    if m or replace:
        path = _file(folder, (m or replace)[1], _TEXT)
        if m:
            old, new = "", m[2]
            summary = f"Añadir una línea a {path.name} con «{new}»."
        else:
            old, new = replace[2], replace[3]
            summary = f"En {path.name}, reemplazar la primera aparición de «{old}» por «{new}»."
        return dict(action="edit", name=path.name, version=_existing(path, _MAX_TEXT),
                    old=old, content=new, summary=summary + " Guardar una copia .bak.")

    m = re.fullmatch(r"(?:recorta|corta) (?:el video )?(.+?) (?:de|desde) (\d{1,5}) (?:a|hasta) (\d{1,5})(?: segundos| s|s)?", text, re.I)
    still = re.fullmatch(r"crea (?:un )?v[ií]deo con (.+?) de (\d{1,3})(?: segundos| s|s)?", text, re.I)
    if m or still:
        source = _file(folder, (m or still)[1], _CLIPS if m else _IMAGES)
        start = int(m[2]) if m else 0
        end = int(m[3] if m else still[2])
        if not 1 <= end - start <= 180:
            raise ValueError("La duración debe estar entre 1 y 180 segundos.")
        name = f"{source.stem[:70]}-{start}-{end}.mp4"
        _new_file(folder / name)
        if m:
            summary = f"Recortar {source.name} del segundo {start} al {end}"
        else:
            summary = f"Crear un video de {end} segundos a partir de {source.name}"
        return dict(action="video", name=source.name, version=_existing(source, _MAX_VIDEO),
                    start=start, length=end-start, output=name, summary=f"{summary} y guardar {name}.")

    return None


def plan(text: str, folder: Path, *, music_only=False) -> dict | None:
    """Prepare an exact, serializable description without opening apps or writing files."""
    if len(text) > 8192:
        return None
    folder = Path(folder).resolve(strict=True)
    text = re.sub(r"^(?:(?:oye )?mark[, ]+)?(?:por favor[, ]+)?", "", text.strip(), flags=re.I)
    details = _youtube_title(text) if music_only else _parse(text, folder)
    if details:
        if any(unicodedata.category(c).startswith("C") and c not in "\t\n\r" for c in text):
            raise ValueError("El comando contiene caracteres de control invisibles.")
        return dict(details, command=text, folder=str(folder))
    return None


def _input(path, version):
    if _existing(path) != version:
        raise ValueError("El archivo cambió. Pide otra propuesta.")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    handle = os.fdopen(os.open(path, flags | getattr(os, "O_NONBLOCK", 0)), "rb")
    try:
        if not os.path.samestat(os.fstat(handle.fileno()), _regular(path)):
            raise ValueError("El archivo cambió mientras se abría.")
    except BaseException:
        handle.close()
        raise
    return handle


def _read_text(path, version):
    with _input(path, version) as src:
        data = src.read(_MAX_TEXT + 1)
    if len(data) > _MAX_TEXT:
        raise ValueError("El archivo excede el límite de texto.")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("Guarda el archivo como UTF-8 antes de leerlo o editarlo.") from None


def _write_new(path, data):
    if len(data) > _MAX_TEXT:
        raise ValueError("El resultado excedería el límite de 16 KiB.")
    with path.open("xb") as target:
        target.write(data)


def _edit(path, proposal):
    original = _read_text(path, proposal["version"])
    old, new = proposal["old"], proposal["content"]
    if old:
        if old not in original:
            raise ValueError("No se encontró el texto exacto. No se modificó el archivo.")
        changed = original.replace(old, new, 1)
    else:
        eol = "\r\n" if "\r\n" in original else "\n"
        separator = "" if not original or original.endswith("\n") else eol
        changed = original + separator + new + eol
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        replacement = Path(tmp) / "nuevo"
        _write_new(replacement, changed.encode("utf-8"))
        replacement.chmod(stat.S_IMODE(_regular(path).st_mode) & 0o777)
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".",
                                         suffix=".bak", delete=False) as backup:
            backup.write(original.encode("utf-8"))
        if _existing(path) != proposal["version"]:
            raise ValueError("El archivo cambió. No guardé la edición.")
        os.replace(replacement, path)
    return f"Actualicé {path.name}. Copia del original en {Path(backup.name).name}."


def _video(source, proposal):
    binary = shutil.which("ffmpeg")
    if not binary:
        raise RuntimeError("Instala FFmpeg y pon su ejecutable en el PATH para editar video.")
    suffix = source.suffix.lower()
    demuxer = (_CLIPS | _IMAGES)[suffix]
    destination = source.parent / proposal["output"]
    with tempfile.TemporaryDirectory(dir=source.parent) as tmp:
        # Use a private copy, a forced container and no network protocols.
        local = Path(tmp) / ("origen" + suffix)
        output = Path(tmp) / "video.mp4"
        with _input(source, proposal["version"]) as src, local.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        cmd = [binary, "-nostdin", "-hide_banner", "-loglevel", "error", "-n",
               "-protocol_whitelist", "file", "-f", demuxer, "-threads", "2"]
        if suffix in _IMAGES:
            cmd += ["-stream_loop", "-1"]
        else:
            cmd += ["-ss", str(proposal["start"])]
        cmd += ["-i", str(local), "-t", str(proposal["length"]), "-map", "0:v:0",
                "-map", "0:a:0?", "-map_metadata", "-1", "-map_chapters", "-1",
                "-vf", "scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,fps=25",
                "-c:v", "libx264", "-threads", "2", "-preset", "veryfast",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart",
                "-abort_on", "empty_output", str(output)]
        try:
            result = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=240)
        except subprocess.TimeoutExpired:
            raise RuntimeError("FFmpeg superó el tiempo límite de 4 minutos.") from None
        if result.returncode or not output.is_file() or output.stat().st_size < 128:
            raise RuntimeError("No pude generar el video. Revisa el archivo, los segundos y FFmpeg con libx264.")
        with output.open("rb") as src, destination.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    return f"Guardé {destination.name} en la carpeta de trabajo. El original se conserva."


def _launch(args):
    child = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
    try:
        code = child.wait(timeout=0.4)
    except subprocess.TimeoutExpired:
        # A GUI app can stay open for hours. Reap it when the window closes.
        threading.Thread(target=child.wait, daemon=True).start()
        return
    if code:
        raise RuntimeError("El sistema rechazó la apertura. Comprueba la instalación y el escritorio gráfico.")


def _open_target(target):
    if sys.platform == "win32":
        os.startfile(target)
    else:
        _launch(["open" if sys.platform == "darwin" else "xdg-open", target])
    return "Envié la solicitud de apertura al sistema."


def _app(app, path):
    title, linux, mac, windows = APPS[app]
    args = [str(path)] if path else []
    if sys.platform == "darwin":
        _launch(["open", "-a", mac, *args])
    else:
        if sys.platform == "win32":
            candidates = []
            for item in windows:
                variable, filename = item.split("/", 1)
                value = os.environ.get(variable)
                if value and os.path.isabs(value):
                    candidates.append(Path(value) / filename)
            binary = next((str(p) for p in candidates if p.is_file()), None)
        else:
            binary = next((exe for name in linux if (exe := shutil.which(name))), None)
        if not binary:
            raise RuntimeError(f"No encuentro {title} en las ubicaciones habituales de este equipo.")
        _launch([binary, *args])
    return f"Pedí al sistema que abra {title}."


def _bounds(x, y, width, height):
    if not (0 <= x < width and 0 <= y < height):
        raise ValueError(f"Usa coordenadas entre (0, 0) y ({width - 1}, {height - 1}).")


def _move_x11(x, y):
    if os.environ.get("WAYLAND_DISPLAY") or os.environ.get("XDG_SESSION_TYPE") == "wayland":
        raise RuntimeError("Mover el cursor en Linux requiere una sesión X11.")
    x11 = ctypes.CDLL("libX11.so.6")
    display, window, integer = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int
    x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x11.XOpenDisplay.restype = display
    x11.XDefaultScreen.argtypes = [display]
    x11.XDisplayWidth.argtypes = x11.XDisplayHeight.argtypes = [display, integer]
    x11.XDefaultRootWindow.argtypes = [display]
    x11.XDefaultRootWindow.restype = window
    x11.XWarpPointer.argtypes = [display, window, window, integer, integer,
                                 ctypes.c_uint, ctypes.c_uint, integer, integer]
    x11.XCloseDisplay.argtypes = [display]
    connection = x11.XOpenDisplay(None)
    if not connection:
        raise RuntimeError("No encuentro un escritorio X11 disponible.")
    try:
        screen = x11.XDefaultScreen(connection)
        _bounds(x, y, x11.XDisplayWidth(connection, screen), x11.XDisplayHeight(connection, screen))
        x11.XWarpPointer(connection, 0, x11.XDefaultRootWindow(connection), 0, 0, 0, 0, x, y)
    finally:
        # XCloseDisplay flushes outstanding requests.
        x11.XCloseDisplay(connection)


def _move_mac(x, y):
    class Point(ctypes.Structure):
        _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]

    class Rect(ctypes.Structure):
        _fields_ = [("origin", Point), ("width", ctypes.c_double), ("height", ctypes.c_double)]

    cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    cg.CGMainDisplayID.restype = ctypes.c_uint32
    cg.CGDisplayBounds.argtypes = [ctypes.c_uint32]
    cg.CGDisplayBounds.restype = Rect
    cg.CGWarpMouseCursorPosition.argtypes = [Point]
    bounds = cg.CGDisplayBounds(cg.CGMainDisplayID())
    _bounds(x, y, int(bounds.width), int(bounds.height))
    if cg.CGWarpMouseCursorPosition(Point(x, y)):
        raise RuntimeError("macOS no autorizó el movimiento del cursor.")


def _move(x, y):
    if sys.platform == "win32":
        user32 = ctypes.windll.user32
        _bounds(x, y, user32.GetSystemMetrics(0), user32.GetSystemMetrics(1))
        if not user32.SetCursorPos(x, y):
            raise RuntimeError("Windows no autorizó el movimiento del cursor.")
    elif sys.platform == "darwin":
        _move_mac(x, y)
    elif sys.platform.startswith("linux"):
        _move_x11(x, y)
    else:
        raise RuntimeError("Este sistema no admite el control del cursor.")
    return f"Envié la orden de mover el cursor a ({x}, {y})."


def _execute(proposal, folder):
    action = proposal["action"]
    path = folder / proposal["name"] if "name" in proposal else None
    if action == "move":
        return _move(proposal["x"], proposal["y"])
    if action == "open":
        return _open_target(proposal["target"])
    if action == "youtube":
        media = _resolve_youtube(proposal)
        _open_target(media["url"])
        if media["videoId"]:
            return f"Pedí al navegador que abra el primer video de YouTube: {media['url']}"
        return "No pude identificar el primer video. Pedí al navegador que abra los resultados de YouTube."
    if action == "app":
        return _app(proposal["app"], path)
    if action == "list":
        files = []
        for entry in folder.iterdir():
            try:
                _file(folder, entry.name)
                _regular(entry)
            except (OSError, ValueError):
                continue
            files.append(entry.name)
            if len(files) == 100:
                break
        return "\n".join(sorted(files)) or "No hay archivos visibles en esta carpeta."
    if action == "read":
        return _read_text(path, proposal["version"]) or "(Archivo vacío)"
    if action == "hash":
        digest = hashlib.sha256()
        with _input(path, proposal["version"]) as src:
            for chunk in iter(lambda: src.read(1024 * 1024), b""):
                digest.update(chunk)
        if _existing(path) != proposal["version"]:
            raise ValueError("El archivo cambió mientras calculaba el resumen. Inténtalo de nuevo.")
        expected = proposal.get("expected")
        if expected:
            match = "coincide" if expected == digest.hexdigest() else "NO coincide"
            return f"El SHA-256 de {path.name} {match} con la referencia.\n{digest.hexdigest()}"
        return f"SHA-256 de {path.name}\n{digest.hexdigest()}\nCompáralo con el valor publicado por la fuente oficial."
    if action == "create":
        _write_new(path, proposal["content"].encode("utf-8"))
        return f"Creé {path.name}."
    if action == "edit":
        # Two browser tabs may approve edits of the same version at once.
        with _EDIT_LOCK:
            return _edit(path, proposal)
    if action == "video":
        return _video(path, proposal)
    raise ValueError("Acción desconocida.")


def _validated(proposal, folder):
    if not (isinstance(proposal, dict) and isinstance(proposal.get("command"), str)
            and isinstance(folder, (str, Path)) and folder):
        raise ValueError("Propuesta incompleta. Pide una nueva acción.")
    current = plan(proposal["command"], folder)
    if not current or current != proposal:
        raise ValueError("La propuesta o el archivo cambió. Pide una nueva acción.")
    return current


def execute(proposal: dict, folder: Path) -> str:
    """Rebuild and compare the server's proposal. Never accept client-supplied approvals."""
    try:
        folder = Path(folder).resolve(strict=True)
        current = _validated(proposal, folder)
        return _execute(current, folder)
    except OSError as exc:
        raise RuntimeError("No pude completar la acción. Revisa los permisos y los programas instalados.") from exc
