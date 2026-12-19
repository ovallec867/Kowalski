"""Mapa de Obsidian de solo lectura. El texto de las notas nunca sale del lector."""
from __future__ import annotations

import os
from pathlib import Path
import posixpath
import re
import stat
import threading
import time
import unicodedata
from urllib.parse import unquote

_MAX_NOTES = 1500
_MAX_BYTES = 24 * 1024 * 1024
_MAX_NOTE = 1024 * 1024
_MAX_ENTRIES = 25000
_MAX_EDGES = 6000
_LOCK = threading.Lock()
_PRIVATE = re.compile(r"(?:^|[ ._-])(?:secrets?|secretos?|tokens?|passwords?|contraseñas?|"
                      r"credentials?|credenciales|api[-_ ]?keys?|id_rsa)(?:$|[ ._-])", re.I)
# Solo interesa el destino. Las etiquetas y los comentarios se quedan en la nota.
_LINK = re.compile(r"`[^`]*`|<!--|-->|%%|(?<!\\)\[\[([^\[\]\n]{1,1024})\]\]|"
                   r"(?<!\\)\[[^\[\]\n]{0,512}\]\((<[^<>\n]{1,1024}>|[^()\n]{1,1024})\)")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


def _key(path):
    return unicodedata.normalize("NFC", path.casefold())


def _regular(info):
    return (stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _index(vault, end, result):
    pending, seen = [vault], 0
    while pending:
        folder = pending.pop()
        try:
            if folder.resolve(strict=True) != folder:
                continue
            with os.scandir(folder) as entries:
                for entry in entries:
                    seen += 1
                    if seen > _MAX_ENTRIES or time.monotonic() > end:
                        result["partial"] = True
                        return
                    name = entry.name
                    if (name.startswith(".") or name.casefold() in {"node_modules", "venv", "__pycache__"}
                            or _PRIVATE.search(name) or not name.isprintable()):
                        continue
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except OSError:
                        result["skipped"] += 1
                        continue
                    if getattr(info, "st_file_attributes", 0) & (
                            stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_HIDDEN):
                        continue
                    path = folder / name
                    if stat.S_ISDIR(info.st_mode):
                        pending.append(path)
                    elif name.lower().endswith(".md") and _regular(info):
                        relative = path.relative_to(vault).as_posix()
                        if info.st_size > _MAX_NOTE or len(relative) > 1024:
                            result["skipped"] += 1
                            continue
                        if len(result["notes"]) >= _MAX_NOTES:
                            result["partial"] = True
                            return
                        result["notes"].append(relative)
        except (OSError, RuntimeError):
            result["skipped"] += 1


def _read(path, remaining):
    # Solo se abren las notas enumeradas en la bóveda. Se vuelve a validar cada entrada.
    info = path.lstat()
    if not _regular(info) or path.resolve(strict=True) != path:
        raise ValueError
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags | getattr(os, "O_BINARY", 0)), "rb") as source:
        opened = os.fstat(source.fileno())
        if not _regular(opened) or not os.path.samestat(info, opened):
            raise ValueError
        return source.read(min(_MAX_NOTE, remaining) + 1)


def _targets(text):
    fence = comment = ""
    for line in text.splitlines():
        if fence:
            if line.lstrip().startswith(fence):
                fence = ""
            continue
        if not comment and (match := _FENCE.match(line)):
            fence = match[1]
            continue
        if not comment and line.startswith(("    ", "\t", "> #archivado ")):
            continue
        for match in _LINK.finditer(line):
            if comment:
                if match[0] == comment:
                    comment = ""
                continue
            if match[0] in ("<!--", "%%"):
                comment = "-->" if match[0] == "<!--" else "%%"
                continue
            wiki, markdown = match.groups()
            if wiki is not None:
                target = wiki.partition("|")[0].removesuffix("\\")
            elif markdown is not None:
                target = markdown.strip("<>").partition(' "')[0]
            else:
                continue
            target = _key(unquote(target).partition("#")[0].strip()).removesuffix(".md")
            if target and ":" not in target and "\\" not in target and not target.startswith("//"):
                yield target, wiki is not None


def _build(vault):
    if not vault.is_dir() or vault.resolve(strict=True) != vault or vault == vault.parent:
        raise ValueError("Revisa la carpeta de Obsidian en Ajustes.")
    end = time.monotonic() + 6
    result = {"notes": [], "links": [], "skipped": 0, "partial": False}
    _index(vault, end, result)
    notes = result["notes"]
    notes.sort(key=_key)
    paths, titles = {}, {}
    for i, note in enumerate(notes):
        key = _key(note[:-3])
        title = posixpath.basename(key)
        paths[key] = i if key not in paths else None
        titles[title] = i if title not in titles else None

    remaining = _MAX_BYTES
    edges = set()
    references = 0
    for i, note in enumerate(notes):
        if remaining <= 0 or time.monotonic() >= end:
            result["partial"] = True
            break
        try:
            raw = _read(vault / note, remaining)
            remaining -= len(raw)
            if len(raw) > _MAX_NOTE or remaining < 0:
                result["partial"] = True
                continue
            text = raw.decode("utf-8-sig")
        except (OSError, RuntimeError, ValueError):
            result["skipped"] += 1
            continue
        parent = _key(posixpath.dirname(note))
        for target, wiki in _targets(text):
            references += 1
            if references > 30000 or len(edges) >= _MAX_EDGES or time.monotonic() >= end:
                result["partial"] = True
                break
            relative = posixpath.normpath(posixpath.join(parent, target)).lstrip("/")
            root = posixpath.normpath(target).lstrip("/")
            if wiki and "/" in target and not target.startswith("."):
                index = paths.get(root, paths.get(relative))
            else:
                index = paths.get(relative, paths.get(root))
            if index is None and "/" not in target:
                index = titles.get(target)
            if index is not None and index != i:
                edges.add((i, index))
        else:
            continue
        break
    result["links"] = sorted(edges)
    return result


def graph(vault: Path) -> dict:
    """Snapshot local, sin caché ni cambios en la bóveda."""
    if not _LOCK.acquire(blocking=False):
        raise ValueError("Ya hay una lectura de la bóveda en curso. Vuelve a intentarlo.")
    try:
        return _build(vault)
    finally:
        _LOCK.release()
