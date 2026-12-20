"""Memoria local de Mark. Solo los registros marcados pertenecen al asistente."""
from __future__ import annotations

import os
import re
import secrets
import stat
import tempfile
import threading
import unicodedata

from datetime import datetime
from pathlib import Path

import task_chat
from tasks import TaskStore

_LOCK = threading.RLock()
_NOTES = "Recuerdos.md"
_TASKS = "Tareas.md"
_HEADER = "<!-- Kowalski v1 -->"
_RECORD = re.compile(r"- (.+) \^km-([0-9a-f]{8})")
_AGENTS = ("Mark", "Ada", "Vega", "Luna", "Iris", "Bruno")
_STOP = set("que con como para por del las una los mis este esta sobre puedes hacer quiero".split())


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold())
                   if not unicodedata.combining(c))


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w{3,}", _fold(text))) - _STOP


def _check(path: Path, *, directory: bool = False) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    valid = stat.S_ISDIR(info.st_mode) if directory else (
        stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    if not valid or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"Ruta de memoria insegura o incompatible: {path.name}.")
    return True


class Memory:
    def __init__(self, vault: Path, agent_names=lambda: _AGENTS):
        self.agent_names = agent_names
        self.tasks = TaskStore(self, _LOCK)
        self.root = Path(os.path.abspath(Path(vault).expanduser())) / "Kowalski"
        with _LOCK:
            self._prepare(self.root)

    @staticmethod
    def _prepare(folder: Path) -> None:
        for part in (*reversed(folder.parents), folder):
            if not _check(part, directory=True):
                part.mkdir(mode=0o700, exist_ok=True)
                _check(part, directory=True)

    def _read(self, name: str) -> str:
        path = self.root / name
        self._prepare(path.parent)
        if not _check(path):
            return ""
        if path.stat().st_size > 8 * 1024 * 1024:
            raise ValueError(f"Archiva una parte de {name}. Supera los 8 MiB.")
        with path.open("r", encoding="utf-8", newline="") as source:
            data = source.read()
        if not data.startswith((_HEADER + "\n", _HEADER + "\r\n")):
            raise ValueError(f"{name} ya existe sin la marca de Kowalski. Se conserva intacto.")
        return data

    def _write(self, name: str, before: str, after: str) -> None:
        path = self.root / name
        self._prepare(path.parent)
        if len(after.encode("utf-8")) > 8 * 1024 * 1024:
            raise ValueError(f"Archiva una parte de {name} antes de añadir más contenido.")
        with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8",
                                         newline="", delete=False) as temp:
            pending = Path(temp.name)
            try:
                temp.write(after)
                temp.close()
                if self._read(name) != before:
                    raise ValueError("La nota cambió mientras la editaba. Vuelve a intentarlo.")
                pending.replace(path)
            finally:
                pending.unlink(missing_ok=True)

    def _append(self, name: str, entry: str) -> None:
        before = self._read(name)
        body = before or f"{_HEADER}\n# {Path(name).stem}\n\n"
        if not body.endswith("\n"):
            body += "\n"
        self._write(name, before, body + entry + "\n")

    def task_stamp(self):
        """Detecta reemplazos de archivo además de cambios en el contenido."""
        with _LOCK:
            self._prepare(self.root)
            try:
                st = (self.root / _TASKS).lstat()
            except FileNotFoundError:
                return "missing"
            return f"{st.st_dev}-{st.st_ino}-{st.st_mtime_ns}-{st.st_ctime_ns}-{st.st_size}"

    def _records(self, source=None):
        source = self._read(_NOTES) if source is None else source
        rows = []
        for index, line in enumerate(source.splitlines()):
            if match := _RECORD.fullmatch(line):
                rows.append({"id": match[2], "text": match[1], "index": index})
        return rows[::-1]

    def overview(self, *, tolerate_errors=False) -> dict:
        with _LOCK:
            result = {}
            for name, reader in (("notes", self._records), ("tasks", self.tasks.list)):
                try:
                    rows = reader()
                    result[name] = [{k: v for k, v in row.items() if k != "index"} for row in rows]
                except (ValueError, OSError) as exc:
                    if not tolerate_errors:
                        raise
                    result[name] = []
                    result[name + "_error"] = str(exc)
            return result

    def _add(self, body: str, receipt=None) -> str:
        body = body.strip()
        if not body or len(body) > 2000:
            raise ValueError("Escribe entre 1 y 2000 caracteres.")
        if re.match(r"\[[ xX]\] ", body):
            body = "Nota: " + body
        existing = self._records()
        key = secrets.token_hex(4)
        while any(row["id"] == key for row in existing):
            key = secrets.token_hex(4)
        self._append(_NOTES, f"- {body} ^km-{key}")
        if receipt is not None:
            receipt.update(kind="note", id=key, created=True)
        return f"Recuerdo guardado ({key}) · {body}"

    def _archive(self, target: str) -> str:
        before = self._read(_NOTES)
        key = _fold(target.strip()).removeprefix("^km-").strip(" #.?!")
        candidates = [r for r in self._records(before)
                      if key in (r["id"], _fold(r["text"]).strip(" #.?!"))]
        if not candidates:
            return "No encontré ese registro. Usa el identificador o el texto completo."
        if len(candidates) != 1:
            return "Hay varias coincidencias. Indica el identificador único del registro."
        row = candidates[0]
        lines = before.splitlines(keepends=True)
        lines[row["index"]] = "> #archivado " + lines[row["index"]]
        self._write(_NOTES, before, "".join(lines))
        return f"Recuerdo archivado. Queda fuera de la memoria activa · {row['text']}"

    def _show(self, query: str = "") -> str:
        rows = [r for r in self._records() if _fold(query) in _fold(r["text"])]
        result = [f"{row['text']} · {row['id']}" for row in rows[:30]]
        if len(rows) > 30:
            result.append(f"Hay {len(rows)-30} registros más en {_NOTES}.")
        return "\n".join(result) or "No encontré recuerdos."

    def handle(self, text: str, receipt=None) -> str | None:
        line = " ".join(text.split()).lstrip("¿¡")
        command = _fold(line).rstrip("?.!")
        with _LOCK:
            response = task_chat.handle(self.tasks, line, receipt)
            if response is not None:
                return response
            if command in ("que recuerdas", "mis notas", "mis recuerdos", "que sabes de mi",
                           "muestra mis notas", "lista mis recuerdos", "que recuerdas de mi"):
                if receipt is not None:
                    receipt.update(kind="memory")
                return self._show()
            search = re.fullmatch(
                r"(?:busca en (?:mis )?(?:notas|recuerdos)|qu[eé] recuerdas (?:de|sobre))"
                r"[: ]+(.+)", line, re.I)
            if search:
                return self._show(search[1].rstrip("?.!"))
            lesson = re.fullmatch(
                r"(?:ens[eé][ñn]a(?:le)? a|entrena a) @?([\w-]+)(?: que |[: ,]+)(.+)", line, re.I)
            if lesson:
                names = self.agent_names()
                agent = next((n for n in names if n.casefold() == lesson[1].casefold()), None)
                if not agent:
                    raise ValueError("Elige un agente entre " + ", ".join(names) + ".")
                return self._add(f"@{agent}: {lesson[2].strip()}", receipt)
            note = re.fullmatch(
                r"(?:recuerda(?: que| esto)?|anota|guarda (?:una )?nota)[: ]+(.+)", line, re.I)
            if note:
                return self._add(note[1], receipt)
            forget = re.fullmatch(r"(?:olvida|archiva el recuerdo)[: ]+(.+)", line, re.I)
            if forget:
                return self._archive(forget[1])
        return None

    def context(self, text: str) -> str:
        """Small local model context. Never include archived records or journal entries."""
        data = self.overview(tolerate_errors=True)
        words = _words(text)
        lessons, facts = [], []
        for row in data["notes"]:
            note = row["text"]
            if note.startswith("@") and ":" in note:
                lessons.append(note)
            else:
                facts.append(note)
        facts.extend("Tarea pendiente: " + " · ".join(filter(None, (
                         row["text"], row["priority"], row["due"], row["time"], row["project"])))
                     for row in data["tasks"]
                     if not row["done"] and not row["archived"] and row["status"] != "Cancelada")
        facts.sort(key=lambda fact: len(words & _words(fact)), reverse=True)
        return "\n".join(entry[:350] for entry in lessons[:8] + facts[:6])[:3200]

    def journal(self, role: str, content: str) -> None:
        who = {"user": "Tú", "tú": "Tú", "assistant": "Mark", "mark": "Mark"}.get(role.lower())
        if not who:
            raise ValueError("Solo se registran mensajes de la persona y de Mark.")
        now = datetime.now()
        # Keep arbitrary model output literal in Markdown, including embedded images.
        body = "\n".join("    " + line for line in content.splitlines())
        with _LOCK:
            self._append(f"Diario/{now:%Y-%m-%d}.md", f"\n## {now:%H:%M:%S} · {who}\n\n{body}")
