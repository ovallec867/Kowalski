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

_LOCK = threading.RLock()
_NOTES = "Recuerdos.md"
_TASKS = "Tareas.md"
_HEADER = "<!-- Kowalski v1 -->"
_RECORD = re.compile(r"- (?:\[([ xX])\] )?(.+) \^km-([0-9a-f]{8})")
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
    def __init__(self, vault: Path):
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

    @staticmethod
    def _records(name: str, data: str) -> list[dict]:
        rows = []
        for index, line in enumerate(data.splitlines()):
            match = _RECORD.fullmatch(line)
            if not match:
                continue
            check, text, key = match.groups()
            if (name == _TASKS) != (check is not None):
                continue
            row = {"id": key, "text": text, "index": index}
            if check is not None:
                row["done"] = check != " "
            rows.append(row)
        return rows[::-1]

    def overview(self) -> dict:
        with _LOCK:
            result = {}
            for key, name in (("notes", _NOTES), ("tasks", _TASKS)):
                rows = self._records(name, self._read(name))
                result[key] = [{k: v for k, v in row.items() if k != "index"} for row in rows]
            return result

    def _add(self, name: str, body: str) -> str:
        body = body.strip()
        if not body or len(body) > 2000:
            raise ValueError("Escribe entre 1 y 2000 caracteres.")
        if name == _NOTES and re.match(r"\[[ xX]\] ", body):
            body = "Nota: " + body
        existing = self._records(name, self._read(name))
        key = secrets.token_hex(4)
        while any(row["id"] == key for row in existing):
            key = secrets.token_hex(4)
        prefix = "- [ ] " if name == _TASKS else "- "
        self._append(name, f"{prefix}{body} ^km-{key}")
        label = "Tarea pendiente" if name == _TASKS else "Recuerdo guardado"
        return f"{label} ({key}) · {body}"

    def _change(self, name: str, target: str, *, done: bool = False) -> str:
        before = self._read(name)
        key = _fold(target.strip()).removeprefix("^km-").strip(" #.?!")
        candidates = [r for r in self._records(name, before)
                      if key in (r["id"], _fold(r["text"]).strip(" #.?!"))]
        if not candidates:
            return "No encontré ese registro. Usa el identificador o el texto completo."
        if len(candidates) != 1:
            return "Hay varias coincidencias. Indica el identificador único del registro."
        row = candidates[0]
        index = row["index"]
        lines = before.splitlines(keepends=True)
        if name == _NOTES:
            # Leave an ordinary, recoverable Markdown quotation outside the active records.
            lines[index] = "> #archivado " + lines[index]
            label = "Recuerdo archivado. Queda fuera de la memoria activa"
        else:
            lines[index] = ("- [x]" if done else "- [ ]") + lines[index][5:]
            label = "Tarea completada" if done else "Tarea reabierta"
        self._write(name, before, "".join(lines))
        return f"{label} · {row['text']}"

    def _show(self, name: str, query: str = "", *, pending: bool = False) -> str:
        rows = self._records(name, self._read(name))
        if pending:
            rows = [row for row in rows if not row["done"]]
        if query:
            rows = [row for row in rows if _fold(query) in _fold(row["text"])]
        if not rows:
            return "No encontré recuerdos." if name == _NOTES else "No hay tareas."
        if name == _TASKS:
            rows.sort(key=lambda row: row["done"])
        result = []
        for row in rows[:30]:
            mark = ("✓ " if row["done"] else "☐ ") if name == _TASKS else ""
            result.append(f"{mark}{row['text']} · {row['id']}")
        if len(rows) > 30:
            result.append(f"Hay {len(rows)-30} registros más en {name}.")
        return "\n".join(result)

    def handle(self, text: str) -> str | None:
        line = " ".join(text.split()).lstrip("¿¡")
        command = _fold(line).rstrip("?.!")
        with _LOCK:
            if command in ("mis tareas", "lista mis tareas", "ver tareas", "tareas",
                           "que tareas tengo", "muestra mis tareas", "tareas pendientes"):
                return self._show(_TASKS, pending=command == "tareas pendientes")
            if command in ("que recuerdas", "mis notas", "mis recuerdos", "que sabes de mi",
                           "muestra mis notas", "lista mis recuerdos", "que recuerdas de mi"):
                return self._show(_NOTES)
            search = re.fullmatch(
                r"(?:busca en (?:mis )?(?:notas|recuerdos)|qu[eé] recuerdas (?:de|sobre))"
                r"[: ]+(.+)", line, re.I)
            if search:
                return self._show(_NOTES, search[1].rstrip("?.!"))
            lesson = re.fullmatch(
                r"(?:ens[eé][ñn]a(?:le)? a|entrena a) @?(\w+)(?: que |[: ,]+)(.+)", line, re.I)
            if lesson:
                agent = lesson[1].capitalize()
                if agent not in _AGENTS:
                    raise ValueError("Elige un agente entre " + ", ".join(_AGENTS) + ".")
                return self._add(_NOTES, f"@{agent}: {lesson[2].strip()}")
            task = re.fullmatch(
                r"(?:(?:(?:a[ñn]ade|agrega|crea|anota|pon)(?: una)?|nueva) )?tarea[: ]+(.+)",
                line, re.I)
            if task:
                return self._add(_TASKS, task[1])
            note = re.fullmatch(
                r"(?:recuerda(?: que| esto)?|anota|guarda (?:una )?nota)[: ]+(.+)", line, re.I)
            if note:
                return self._add(_NOTES, note[1])
            change = re.fullmatch(r"(completa|termina|reabre) (?:la )?tarea[: ]+(.+)", line, re.I)
            if change:
                return self._change(_TASKS, change[2], done=change[1].lower() != "reabre")
            forget = re.fullmatch(r"(?:olvida|archiva el recuerdo)[: ]+(.+)", line, re.I)
            if forget:
                return self._change(_NOTES, forget[1])
        return None

    def context(self, text: str) -> str:
        """Small local model context. Never include archived records or journal entries."""
        data = self.overview()
        words = _words(text)
        lessons, facts = [], []
        for row in data["notes"]:
            note = row["text"]
            if note.startswith("@") and ":" in note:
                lessons.append(note)
            else:
                facts.append(note)
        facts.extend("Tarea pendiente: " + row["text"] for row in data["tasks"] if not row["done"])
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
