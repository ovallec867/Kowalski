"""Tareas de Mark. El archivo Markdown es la única fuente de datos."""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from hashlib import sha256
import json
import re
import secrets

_NAME = "Tareas.md"
_HEADER = "<!-- Kowalski v1 -->\n# Tareas\n\n"
_LINE = re.compile(r"- \[([ xX])\] (.+) \^km-([0-9a-f]{8})[ \t]*")
_META = re.compile(r"\s*<!-- km-meta (\{.*\}) -->\s*")
_PRIORITIES = ("Urgente", "Alta", "Media", "Baja")
_STATUSES = ("Pendiente", "En progreso", "En espera", "Completada", "Cancelada")
_REPEATS = ("Nunca", "Diaria", "Semanal", "Mensual")
_FIELDS = {"text", "description", "start", "due", "time", "priority", "status", "project",
           "tags", "subtasks", "reminder", "repeat", "archived", "done"}
_SAVED = (_FIELDS - {"text", "done"}) | {"id", "created", "completed"}


def _defaults() -> dict:
    return dict(text="", description="", start="", due="", time="", priority="Media",
                status="Pendiente", project="", tags=[], subtasks=[], reminder="",
                repeat="Nunca", archived=False, done=False, created="", completed="")


def _string(value, limit, name, *, required=False):
    if not isinstance(value, str) or re.search(r"[\x00-\x1f\x7f\x85\u2028\u2029\ud800-\udfff]", value):
        raise ValueError(f"{name} debe contener una sola línea de texto.")
    value = value.strip()
    if (required and not value) or len(value) > limit:
        raise ValueError(f"{name} debe tener entre {int(required)} y {limit} caracteres.")
    return value


def _validate(row):
    row["text"] = _string(row["text"], 2000, "El título", required=True)
    row["project"] = _string(row["project"], 160, "El proyecto")
    if (not isinstance(row["description"], str) or len(row["description"]) > 12000
            or re.search(r"[\ud800-\udfff]", row["description"])):
        raise ValueError("La descripción debe ser texto válido de hasta 12000 caracteres.")
    if row["priority"] not in _PRIORITIES or row["status"] not in _STATUSES or row["repeat"] not in _REPEATS:
        raise ValueError("Revisa la prioridad, el estado y la repetición de la tarea.")
    if not isinstance(row["done"], bool) or not isinstance(row["archived"], bool):
        raise ValueError("Las marcas de tarea completada y archivada deben ser booleanas.")
    if not isinstance(row["tags"], list) or len(row["tags"]) > 50:
        raise ValueError("Usa una lista de hasta 50 etiquetas.")
    row["tags"] = list(dict.fromkeys(_string(t, 80, "La etiqueta", required=True) for t in row["tags"]))
    if not isinstance(row["subtasks"], list) or len(row["subtasks"]) > 200:
        raise ValueError("Usa una lista de hasta 200 subtareas.")
    items = []
    for item in row["subtasks"]:
        if not isinstance(item, dict) or set(item) != {"text", "done"} or not isinstance(item["done"], bool):
            raise ValueError("Cada subtarea necesita un título y una marca de completada.")
        items.append(dict(text=_string(item["text"], 500, "La subtarea", required=True), done=item["done"]))
    row["subtasks"] = items
    try:
        for key in ("start", "due"):
            if row[key] != "" and date.fromisoformat(row[key]).isoformat() != row[key]:
                raise ValueError
        for key, reader, length in (("time", time, 5), ("reminder", datetime, 16)):
            value = row[key]
            if value != "" and (len(value) != length or reader.fromisoformat(value).isoformat(timespec="minutes") != value):
                raise ValueError
        for key in ("created", "completed"):
            if row[key] != "":
                if "T" not in row[key]:
                    raise ValueError
                datetime.fromisoformat(row[key])
    except (TypeError, ValueError) as exc:
        raise ValueError("Revisa las fechas y horas de la tarea.") from exc
    if row["due"] and row["start"] > row["due"]:
        raise ValueError("La fecha de inicio debe ser anterior o igual al vencimiento.")


def _apply(row, changes, now):
    if not isinstance(changes, dict) or changes.keys() - _FIELDS:
        raise ValueError("Hay campos de tarea desconocidos o de solo lectura.")
    row.update(changes)
    _validate(row)
    if "done" in changes:
        if "status" in changes and row["done"] != (row["status"] == "Completada"):
            raise ValueError("La casilla y el estado de la tarea no coinciden.")
        if row["done"]:
            row["status"] = "Completada"
        elif row["status"] == "Completada":
            row["status"] = "Pendiente"
    row["done"] = row["status"] == "Completada"
    row["completed"] = (row["completed"] or now) if row["done"] else ""


def _version(checkbox, comment):
    return sha256((checkbox + "\n" + comment).encode()).hexdigest()[:24]


@dataclass
class _Record:
    task: dict
    start: int = -1
    stop: int = -1
    successor: str = ""
    month_day: int = 0


def _unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Clave repetida.")
    return result


def _metadata(comment, key, line_number):
    try:
        matched = _META.fullmatch(comment)
        if not matched:
            raise ValueError
        data = json.loads(matched[1], object_pairs_hook=_unique_keys)
        if data.get("id") != key or data.keys() - _SAVED - {"next", "month_day"}:
            raise ValueError
        if "next" in data and (data["next"] == key or not re.fullmatch("[0-9a-f]{8}", data["next"])):
            raise ValueError
        if "month_day" in data and (type(data["month_day"]) is not int or not 1 <= data["month_day"] <= 31):
            raise ValueError
        return data
    except (ValueError, TypeError, RecursionError) as exc:
        raise ValueError(f"Revisa los metadatos de {key} en Tareas.md, línea {line_number}.") from exc


def _parse(lines):
    records = {}
    i = 0
    while i < len(lines):
        start = i
        line = lines[i].rstrip("\r\n")
        i += 1
        match = _LINE.fullmatch(line)
        if not match:
            if line.lstrip().startswith("<!-- km-meta"):
                raise ValueError(f"Metadatos sin una tarea asociada en Tareas.md, línea {i}.")
            continue
        checked, title, key = match.groups()
        if key in records:
            raise ValueError(f"Identificador repetido en Tareas.md ({key}). Revisa la línea {i}.")
        comment, meta = "", {}
        if i < len(lines) and lines[i].lstrip().startswith("<!-- km-meta"):
            comment = lines[i].rstrip("\r\n")
            i += 1
            meta = _metadata(comment, key, i)
        successor = meta.pop("next", "")
        month_day = meta.pop("month_day", 0)
        row = _defaults()
        row.update(meta, text=title, done=checked != " ", id=key, version=_version(line, comment))
        _validate(row)
        # Obsidian only edits the visible checkbox. Its current state takes precedence.
        if row["done"]:
            row["status"] = "Completada"
        else:
            if row["status"] == "Completada":
                row["status"] = "Pendiente"
            row["completed"] = ""
        records[key] = _Record(row, start, i, successor, month_day)
    return records


def _render(record, original, newline):
    row = record.task
    box = "x" if row["done"] else " "
    line = f"- [{box}] {row['text']} ^km-{row['id']}"
    old = _LINE.fullmatch(original)
    if old and old[2].strip() == row["text"] and (old[1] != " ") == row["done"]:
        line = original
    meta = {key: row[key] for key in _SAVED}
    if record.successor:
        meta["next"] = record.successor
    if record.month_day:
        meta["month_day"] = record.month_day
    # A user description must never close the comment or inject a new Markdown line.
    raw = json.dumps(meta, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    for char in "<>\x85\u2028\u2029":
        raw = raw.replace(char, f"\\u{ord(char):04x}")
    raw = raw.replace("--", r"\u002d\u002d")
    comment = f"<!-- km-meta {raw} -->"
    row["version"] = _version(line, comment)
    return line + newline + comment


def _save(memory, before, lines, changed):
    newline = "\r\n" if "\r\n" in before else "\n"
    additions = []
    # Replace only the affected slices. Unmanaged notes and other records stay byte-for-byte.
    for record in sorted(changed, key=lambda r: r.start, reverse=True):
        if record.start < 0:
            additions.append(_render(record, "", newline))
            continue
        first = lines[record.start].rstrip("\r\n")
        last = lines[record.stop - 1]
        ending = last[len(last.rstrip("\r\n")):]
        block = _render(record, first, newline)
        lines[record.start:record.stop] = [block + ending]
    body = "".join(lines) or _HEADER
    if additions:
        if not body.endswith("\n"):
            body += newline
        body += newline.join(additions) + newline
    memory._write(_NAME, before, body)


def _fresh_id(reserved):
    key = secrets.token_hex(4)
    while key in reserved:
        key = secrets.token_hex(4)
    reserved.add(key)
    return key


def _copy(row, reserved, now):
    return {**row, "id": _fresh_id(reserved), "created": now, "completed": "",
            "done": False, "status": "Pendiente", "archived": False,
            "subtasks": [dict(item, done=False) for item in row["subtasks"]]}


def _anchor(row):
    return row["due"] or row["start"] or row["reminder"][:10]


def _recur(record, reserved, now):
    row = record.task
    if not row["done"] or row["repeat"] == "Nunca" or record.successor or row["archived"]:
        return None
    row["completed"] = row["completed"] or now
    child = _Record(_copy(row, reserved, now))
    anchor = date.fromisoformat(_anchor(row) or row["completed"][:10])
    try:
        if row["repeat"] == "Mensual":
            year, month = anchor.year + int(anchor.month == 12), anchor.month % 12 + 1
            child.month_day = record.month_day or anchor.day
            following = date(year, month, min(child.month_day, calendar.monthrange(year, month)[1]))
        else:
            following = anchor + timedelta(days=1 if row["repeat"] == "Diaria" else 7)
        delta = following - anchor
        target = child.task
        for key in ("start", "due"):
            if row[key]:
                target[key] = (date.fromisoformat(row[key]) + delta).isoformat()
        if row["reminder"]:
            target["reminder"] = (datetime.fromisoformat(row["reminder"]) + delta).isoformat(timespec="minutes")
        if not row["due"] and not row["start"]:
            target["due"] = following.isoformat()
    except (OverflowError, ValueError) as exc:
        raise ValueError("La fecha de la siguiente repetición queda fuera del calendario.") from exc
    record.successor = child.task["id"]
    return child


class TaskStore:
    def __init__(self, memory, lock):
        self.memory = memory
        self.lock = lock

    def _read(self):
        before = self.memory._read(_NAME)
        lines = before.splitlines(keepends=True)
        records = _parse(lines)
        reserved = set(records) | {r.successor for r in records.values()}
        return before, lines, records, reserved

    def list(self) -> list[dict]:
        with self.lock:
            before, lines, records, reserved = self._read()
            # A checkbox marked externally can also finish a recurring occurrence.
            now = datetime.now().isoformat(timespec="seconds")
            changed, children = [], []
            for record in records.values():
                if child := _recur(record, reserved, now):
                    changed.extend((record, child))
                    children.append(child)
            if changed:
                _save(self.memory, before, lines, changed)
            return [r.task for r in reversed([*records.values(), *children])]

    def mutate(self, payload: dict) -> dict:
        if not isinstance(payload, dict) or payload.get("op") not in (
                "create", "update", "duplicate", "archive", "restore", "delete"):
            raise ValueError("Operación de tareas desconocida.")
        op, patch = payload["op"], payload.get("task", {})
        with self.lock:
            before, lines, records, reserved = self._read()
            now = datetime.now().isoformat(timespec="seconds")
            if op == "create":
                record = _Record(dict(_defaults(), id=_fresh_id(reserved), created=now))
            else:
                key = payload.get("id")
                if not isinstance(key, str) or key not in records:
                    raise ValueError("La tarea ya no existe o falta su identificador. Actualiza la lista.")
                record = records[key]
                if record.task["version"] != payload.get("version"):
                    raise ValueError("La tarea cambió. Actualiza la lista antes de volver a editarla.")
                if op == "delete":
                    if payload.get("confirm") is not True:
                        raise ValueError("Confirma la eliminación de la tarea.")
                    del lines[record.start:record.stop]
                    self.memory._write(_NAME, before, "".join(lines))
                    return record.task
                if op == "duplicate":
                    record = _Record(_copy(record.task, reserved, now))
                if op in ("archive", "restore"):
                    patch = {"archived": op == "archive"}
            previous = _anchor(record.task), record.task["repeat"]
            _apply(record.task, patch, now)
            if previous != (_anchor(record.task), record.task["repeat"]):
                record.month_day = 0
            changed = [record]
            if child := _recur(record, reserved, now):
                changed.append(child)
            _save(self.memory, before, lines, changed)
            return record.task
