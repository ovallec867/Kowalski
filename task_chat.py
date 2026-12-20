"""Órdenes deterministas. Una coincidencia ambigua nunca modifica la bóveda."""
from datetime import date, datetime, timedelta
import re
import unicodedata

from tasks import TaskStore

_CREATE = re.compile(
    r"(?:(?:(?:añade|agrega|crea|anota|pon)(?: una| la)?|nueva) )?tarea[: ]+(.+)", re.I)
_CHANGE = re.compile(
    r"(completa|termina|reabre|archiva|restaura|duplica|cancela|inicia|pausa) (?:la )?tarea[: ]+(.+)", re.I)
_DELETE = re.compile(r"(?:borra|elimina) (?:la )?tarea[: ]+(.+)", re.I)
_DATE = r"(hoy|mañana|pasado mañana|\d{4}-\d{2}-\d{2})"
_TIME = r"(?: a las? (\d{1,2}:\d{2}))?"
_LISTS = ("mis tareas", "lista mis tareas", "ver tareas", "tareas", "que tareas tengo",
          "muestra mis tareas", "tareas pendientes", "tareas de hoy", "mis tareas de hoy",
          "tareas para hoy", "tareas atrasadas", "tareas completadas", "tareas archivadas",
          "tareas de esta semana", "tareas de manana", "proximas tareas", "tareas proximas")


def _plain(text):
    normalized = unicodedata.normalize("NFD", text.casefold())
    return "".join(c for c in normalized if not unicodedata.combining(c)).strip(" #.?!¿¡")


def _day(value):
    index = {"hoy": 0, "mañana": 1, "pasado mañana": 2}.get(value.lower())
    if index is not None:
        return (date.today() + timedelta(days=index)).isoformat()
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise ValueError("Esa fecha no existe. Usa el formato AAAA-MM-DD.") from None


def _fields(title):
    fields = {}
    # Aceptar los modificadores en cualquier orden al final del título.
    while True:
        if m := re.search(r" #([\w-]+)$", title):
            fields.setdefault("tags", []).insert(0, m[1])
        elif m := re.search(r" (?:con )?prioridad (urgente|alta|media|baja)$", title, re.I):
            fields["priority"] = m[1].capitalize()
        elif m := re.search(r" (?:para |el )?" + _DATE + _TIME + "$", title, re.I):
            fields["due"] = _day(m[1])
            if m[2]:
                fields["time"] = m[2].zfill(5)
        elif m := re.search(r' (?:en )?proyecto "([^"]+)"$', title, re.I):
            fields["project"] = m[1]
        else:
            break
        title = title[:m.start()].rstrip()
    return dict(text=title, **fields)


def _target(store, value):
    key = _plain(value).removeprefix("^km-")
    rows = store.list()
    found = [r for r in rows if r["id"] == key] or [r for r in rows if _plain(r["text"]) == key]
    if not found:
        return None, "No encontré esa tarea. Usa su identificador o el título completo."
    if len(found) > 1:
        return None, "Hay varias coincidencias. Indica el identificador único de la tarea."
    return found[0], None


def deletion(store, command):
    match = _DELETE.fullmatch(command.strip())
    if not match:
        return None
    task, error = _target(store, match[1])
    if error:
        raise ValueError(error)
    return {"action": "delete_task", "id": task["id"], "version": task["version"],
            "summary": f'Eliminar «{task["text"]}» de la bóveda de forma permanente.'}


def _overview(rows, query):
    now = datetime.now()
    today = now.date().isoformat()
    first = now.date() - timedelta(days=now.weekday())
    last = (first + timedelta(days=6)).isoformat()
    result = []
    for row in rows:
        if row["archived"] != ("archivadas" in query):
            continue
        day = row["due"] or row["start"]
        if "completadas" in query:
            if not row["done"]:
                continue
        elif query not in _LISTS[:6] and "archivadas" not in query:
            if row["done"] or row["status"] == "Cancelada":
                continue
            if "hoy" in query and day != today:
                continue
            if "manana" in query and day != (now.date()+timedelta(days=1)).isoformat():
                continue
            if "semana" in query and not first.isoformat() <= day <= last:
                continue
            if "proximas" in query and day <= today:
                continue
            if "atrasadas" in query and (not row["due"] or
                    row["due"]+"T"+(row["time"] or "23:59") >= now.isoformat(timespec="minutes")):
                continue
        details = " · ".join(filter(None, [row["text"], row["status"], day, row["time"], row["id"]]))
        result.append(("✓ " if row["done"] else "☐ ") + details)
    return "\n".join(result[:30]) + (f"\nHay {len(result)-30} más." if len(result)>30 else "") or "No hay tareas."


def handle(store: TaskStore, line: str, receipt=None):
    query = _plain(line)
    if query in _LISTS:
        if receipt is not None:
            receipt.update(kind="tasks")
        return _overview(store.list(), query)
    if match := _CREATE.fullmatch(line):
        item = store.mutate({"op": "create", "task": _fields(match[1])})
        if receipt is not None:
            receipt.update(kind="task", id=item["id"], created=True)
        return f'Tarea pendiente ({item["id"]}) · {item["text"]} ' + " ".join(
            filter(None, [item["due"], item["time"], item["project"]]))
    op = "update"
    if match := _CHANGE.fullmatch(line):
        verb, target = match[1].casefold(), match[2]
        op = {"duplica": "duplicate", "archiva": "archive", "restaura": "restore"}.get(verb, op)
        status = {"reabre": "Pendiente", "inicia": "En progreso", "pausa": "En espera",
                  "cancela": "Cancelada"}.get(verb, "Completada")
        patch = {"status": status} if op == "update" else {}
    elif match := re.fullmatch(r"(?:recuérdame|recuerdame|avísame|avisame) (?:la )?tarea (.+?) (?:el )?"
                               + _DATE + r" a las? (\d{1,2}:\d{2})[.!]?", line, re.I):
        target = match[1]
        patch = {"reminder": _day(match[2])+"T"+match[3].zfill(5)}
    elif match := re.fullmatch(r"(?:programa|mueve) (?:la )?tarea (.+?) para "+_DATE+_TIME, line, re.I):
        target = match[1]
        patch = {"due": _day(match[2]), "time": match[3].zfill(5) if match[3] else ""}
    elif match := re.fullmatch(r"(?:cambia|pon) (?:la )?prioridad de (?:la )?tarea (.+?) a (urgente|alta|media|baja)", line, re.I):
        target, patch = match[1], {"priority": match[2].capitalize()}
    else:
        return None
    item, error = _target(store, target)
    if error:
        return error
    saved = store.mutate({"op": op, "id": item["id"], "version": item["version"], "task": patch})
    if receipt is not None:
        receipt.update(kind="task", id=saved["id"])
    label = {"archive": "Archivada", "restore": "Restaurada", "duplicate": "Duplicada"}.get(
        op, " · ".join(patch.values()))
    return f'{label} · {saved["text"]} · {saved["id"]}'
