"""Frases cotidianas de alcance limitado. Nunca ejecutan lo que dice el modelo."""
from datetime import datetime
import re

import actions
import task_chat


_ASK = re.compile(r"(?:(?:me )?(?:puedes|podr[ií]as) )(?:por favor,? )?", re.I)
_PLEASE = r"(?:por favor|porfa)"
_UNCERTAIN = re.compile(r"\b(?:quiz[aá]s?|tal vez|si puedes|si se puede|o tal vez|mejor no|no quiero|no lo hagas)\b", re.I)
_DAY = r"(?:pasado ma[ñn]ana|ma[ñn]ana|hoy|\d{4}-\d{2}-\d{2})"
_HOURS = "una dos tres cuatro cinco seis siete ocho nueve diez once doce".split()
_PERIOD = r"(?:[ap]\.? ?m\.?|del d[ií]a|(?:de la|por la|de) (?:ma[ñn]ana|tarde|noche))"
_CLOCK = (r"a las? (?P<hour>\d{1,2}|" + "|".join(_HOURS) + r")"
          r"(?::(?P<minute>\d{2})| y (?P<spoken>media|cuarto))?"
          fr"(?: ?(?P<period>{_PERIOD}))?")
_DATE = fr"(?P<day>{_DAY})"
_TITLE = r"(?P<title>.+?)"
_WHEN = re.compile(fr" (?P<day>{_DAY}) {_CLOCK}$", re.I)
_REMINDERS = [re.compile(pattern, re.I) for pattern in (
    fr"{_DATE},? {_CLOCK},? {_TITLE}",
    fr"{_TITLE},? {_DATE},? {_CLOCK}",
    fr"{_DATE},? {_TITLE},? {_CLOCK}",
    fr"{_CLOCK},? {_TITLE},? {_DATE}",
)]
_LIST = re.compile(
    r"(?:qu[eé] (?:tareas |pendientes )?tengo(?: que hacer| pendiente| agendado)?|"
    r"(?:mis )?(?:tareas|pendientes)|(?:muestra|mu[eé]strame|ver|mostrar(?:me)?) mis (?:tareas|pendientes))"
    r"(?: (?:para |de )?(hoy|ma[ñn]ana|esta semana))?", re.I)
_NEW = re.compile(
    r"(?:(?:anota|anotar|apunta|apuntar|guarda|guardar) como tarea|"
    r"(?:(?:necesito|quiero) )?(?:crea|crear|agrega|agregar|a[ñn]ade|a[ñn]adir) (?:una )?tarea)"
    r"[: ]+(.+)", re.I)
_NOTE = re.compile(
    r"(?:(?:anota|anotar|apunta|apuntar|recuerda|tomar? nota de|guardar?(?: en (?:tu|mi) memoria)?) que |"
    r"(?:guarda|guardar) (?:una )?nota[: ]+)(.+)", re.I)
_TIMER = re.compile(r"(?:pon(?:me)?|poner(?:me)?|inicia|iniciar|crea|crear|programa|programar)"
                    r" (?:un )?temporizador (.+)", re.I)


def _day(value):
    return value.lower().replace("manana", "mañana")


def normalize(command: str) -> str:
    """Solo quitar cortesía cuando el resto sea una orden local concreta y conocida."""
    if len(command) > 500 or not command.isprintable():
        return command
    line = " ".join(command.split()).lstrip("¡¿")
    line = re.sub(fr"^{_PLEASE},? [¿¡]?", "", line, flags=re.I)
    asked = _ASK.match(line)
    if asked:
        line = line[asked.end():]
    line = re.sub(fr",? {_PLEASE}[.!?]?$", "", line, flags=re.I)
    line = line.rstrip(".!?")
    if match := _LIST.fullmatch(line):
        if day := match[1]:
            return "Tareas de " + _day(day)
        if "pendiente" in line.lower() or "que hacer" in line.lower():
            return "Tareas pendientes"
        if line.lower() not in ("qué tengo", "que tengo"):
            return "Mis tareas"
    if re.fullmatch(r"(?:ver|mostrar(?:me)?|mu[eé]strame|muestra) mis (notas|recuerdos)", line, re.I):
        return "Mis recuerdos"
    if _UNCERTAIN.search(line) or re.search(r"[¿?¡!;]", line):
        return command
    if not asked and ("?" in command or "¿" in command):
        return command
    if match := re.fullmatch(r"(?:abre|[aá]breme|abrir(?:me)?) (?:el |la )?(.+)", line, re.I):
        target = match[1].casefold()
        if target in actions.SITES or target in actions.APPS or target in actions.ALIASES:
            return "Abre " + match[1]
    if match := _TIMER.fullmatch(line):
        return "Pon un temporizador " + match[1]
    if match := _NEW.fullmatch(line):
        return _task_time("Tarea: " + match[1])
    if re.match(r"^tarea[: ]", line, re.I):
        return _task_time(line) if _WHEN.search(line) else command
    if match := _NOTE.fullmatch(line):
        if not asked and re.match(r"^(?:recuerda que|guarda (?:una )?nota) ", command, re.I):
            return command
        return "Recuerda que " + match[1]
    if asked:
        line = re.sub(r"^(?:recordar|avisar)(?:me)? ", "Recuérdame ", line, flags=re.I)
    if re.match(r"^(?:recu[eé]rdame|av[ií]same) ", line, re.I):
        if re.match(r"^\w+ (?:la )?tarea ", line, re.I):
            return _task_time(line)
        return line
    return command


def _task_time(line):
    match = _WHEN.search(line)
    if match:
        return f"{line[:match.start()]} {_day(match['day'])} a las {_time(match)}"
    return line


def _time(match):
    raw = match["hour"].lower()
    hour = _HOURS.index(raw) + 1 if raw in _HOURS else int(raw)
    minute = int(match["minute"] or 0)
    if match["spoken"]:
        minute = 30 if match["spoken"].lower() == "media" else 15
    period = (match["period"] or "").lower()
    if period:
        if not 1 <= hour <= 12:
            raise ValueError("Usa una hora de 1 a 12 cuando indiques mañana, tarde o noche.")
        if period.startswith("del ") and hour != 12:
            raise ValueError("Para esa hora, indica si es de la mañana o de la tarde.")
        pm = period.replace(".", "").replace(" ", "") == "pm"
        after_noon = (pm or period.startswith("del ") or period.endswith("tarde")
                      or (period.endswith("noche") and hour != 12))
        hour = hour % 12 + (12 if after_noon else 0)
    if hour >= 24 or minute >= 60:
        raise ValueError("Esa hora no existe. Prueba con las 09:30 o las 18:00.")
    return f"{hour:02}:{minute:02}"


def reminder(command: str) -> dict | None:
    """Campos de una tarea con aviso. Los temporizadores y avisos de tareas existentes siguen su ruta."""
    if len(command) > 500 or not command.isprintable() or _UNCERTAIN.search(command):
        return None
    request = re.fullmatch(r"(?:recu[eé]rdame|av[ií]same) (?:que )?(.+)", command, re.I)
    if not request or re.search(r"[¿?¡!;]", command):
        return None
    value = request[1]
    if re.match(r"(?:(?:la )?tarea|en|dentro de|qu[eé]|c[oó]mo|cu[aá]ndo|si|d[oó]nde|qui[eé]n|no)\b", value, re.I):
        return None
    for pattern in _REMINDERS:
        if match := pattern.fullmatch(value):
            text = re.sub(r"^(?:que )?(?:(?:tengo que|necesito|debo|hay que) )?", "",
                          match["title"], flags=re.I)
            if (re.search(fr"\b(?:{_DAY}|a las? (?:\d+|{'|'.join(_HOURS)}))\b", text, re.I)
                    or re.match(fr"^(?:o|no|y|menos|{_PERIOD})\b", text, re.I)):
                raise ValueError("Para cada aviso, dime una sola fecha y hora.")
            due = task_chat._day(_day(match["day"]))
            clock = _time(match)
            when = due + "T" + clock
            if datetime.fromisoformat(when) <= datetime.now():
                raise ValueError("Esa hora ya pasó. Elige una fecha y hora futuras para recibir el aviso.")
            return dict(text=text, due=due, time=clock, reminder=when)
    if re.search(fr"\b(?:{_DAY}|a las? \d+)\b", value, re.I):
        raise ValueError("Dime el día, la hora y el motivo. Prueba «Recuérdame mañana a las 9 llamar a mamá».")
    return None


def alerts(tasks, timers):
    """Mostrar también los avisos con fecha que se guardan en las tareas."""
    now = datetime.now()
    cutoff = now.isoformat(timespec="minutes")
    upcoming = sorted((t for t in tasks if t["reminder"] > cutoff and not t["archived"] and not t["done"]
                       and t["status"] != "Cancelada"), key=lambda t: t["reminder"])
    timers = [t for t in timers if t["end"] > now.timestamp()]
    lines = []
    for task in upcoming[:30]:
        when = datetime.fromisoformat(task["reminder"])
        lines.append(f'{when:%d/%m/%Y a las %H:%M} · {task["text"]}')
    if len(upcoming) > 30:
        lines.append(f"Hay {len(upcoming)-30} más en Tareas.")
    if timers:
        lines.append("Temporizadores")
        for timer in timers[:30]:
            when = datetime.fromtimestamp(timer["end"])
            lines.append(f'{when:%H:%M:%S} · {timer["label"]}')
    return "\n".join(lines) if lines else "No tienes recordatorios programados."

# Intenciones sin contenido. Ofrecer un formulario no implica escribir en la bóveda.
_FORMS = (
    (r"(?:(?:crear?|a[nñ]adir|agregar?|apuntar?|anotar?) )?(?:una |nueva )?tarea",
     "task", "¿Qué tienes pendiente? Puedes escribir la tarea o dictarla antes de guardarla."),
    (r"(?:(?:guardar?|anotar?|apuntar?|crear?) )?(?:una |nueva )?(?:idea|nota)",
     "note", "¿Qué quieres recordar? Escribe o dicta tu idea para guardarla en Memoria."),
    (r"(?:(?:programar?|poner|crear?|agregar?) )?(?:un |nuevo )?(?:recordatorio|aviso)|que me recuerdes algo|recordarme algo",
     "reminder", "Elige el día y la hora del aviso. Mantén la página de Mark abierta para recibirlo."),
)


def form_prompt(command):
    text = command.lower().strip(" ¿¡!?.")
    for pattern, kind, reply in _FORMS:
        if re.fullmatch(r"(?:(?:quiero|necesito|puedes|me puedes) )?(?:" + pattern + ")", text):
            return {"reply": reply, "receipt": {"kind": "form", "form": kind}}
    return None
