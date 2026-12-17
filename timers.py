"""Temporizadores locales. El navegador avisa y el usuario descarta cada aviso."""
from __future__ import annotations

import json
import math
from pathlib import Path
import re
import secrets
import stat
import tempfile
import threading
import time

_LOCK = threading.RLock()
_NUMBERS = {"un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
            "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "quince": 15,
            "veinte": 20, "veinticinco": 25, "treinta": 30, "media": 0.5}
_DURATION = re.compile(
    r"(\d{1,9}|" + "|".join(_NUMBERS) + r")\s*(segundos?|seg|s|minutos?|min|m|horas?|h|d[ií]as?|d)\b",
    re.I)
_START = re.compile(
    r"(?:(?:pon(?:me)?|inicia|crea|programa|activa) )?(?:un )?temporizador(?: de| por| para)? "
    r"|(?:recu[eé]rdame|av[ií]same) (?:dentro de|en) ", re.I)
_STOP = re.compile(
    r"(?:cancelar?|quita|det[eé]n|descarta|para) (?:el )?(?:temporizador|recordatorio)"
    r"(?: #?(.+))?", re.I)


def _parse(value: str) -> tuple[int, str]:
    seconds = 0
    labels = []
    while match := _DURATION.match(value):
        number, unit = match.groups()
        factor = {"s": 1, "m": 60, "h": 3600, "d": 86400}[unit.lower()[0]]
        amount = _NUMBERS.get(number.lower(), 0) if number.isalpha() else int(number)
        if amount == 0 or (amount == 0.5 and factor != 3600):
            raise ValueError("Usa cantidades positivas. Puedes decir «media hora».")
        seconds += int(amount * factor)
        labels.append(match[0])
        value = value[match.end():].lstrip(" ,")
        if factor == 3600 and re.match(r"y media\b", value, re.I):
            labels.append("y media")
            seconds += 1800
            value = value[7:].lstrip(" ,")
        if value.lower().startswith("y ") and _DURATION.match(value[2:]):
            value = value[2:]
    if not 1 <= seconds <= 365 * 86400:
        raise ValueError("Indica una duración de 1 segundo a 365 días. Prueba «Temporizador 5 minutos».")
    label = re.sub(r"^(?:para |llamad[oa] |[:–-] *)", "", value, flags=re.I)
    if len(label) > 160:
        raise ValueError("Usa un nombre de hasta 160 caracteres para el temporizador.")
    return seconds, label or " ".join(labels)


def _remaining(seconds: int) -> str:
    if seconds <= 0:
        return "Terminado"
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


class Timers:
    def __init__(self, path: Path):
        self.path = Path(path).expanduser()

    def _read(self) -> list[dict]:
        if self.path.parent.is_symlink() or self.path.is_symlink():
            raise ValueError("Los temporizadores necesitan una ruta sin enlaces simbólicos.")
        if not self.path.exists():
            return []
        info = self.path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("La ruta de temporizadores debe ser un archivo normal.")
        try:
            rows = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(rows, list) or not all(
                isinstance(row, dict) and row.keys() == {"id", "label", "end"}
                and isinstance(row["id"], str) and re.fullmatch("[0-9a-f]{8}", row["id"])
                and isinstance(row["label"], str) and 0 < len(row["label"]) <= 160
                and type(row["end"]) in (int, float) and 0 <= row["end"] < 253402300800
                for row in rows
            ) or len({r["id"] for r in rows}) != len(rows):
                raise ValueError
        except ValueError as exc:
            raise ValueError("El archivo de temporizadores tiene un formato inesperado. Se conserva intacto.") from exc
        return sorted(rows, key=lambda r: r["end"])

    def _save(self, rows: list[dict]) -> None:
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        temp = tempfile.NamedTemporaryFile(dir=self.path.parent, mode="w", encoding="utf-8",
                                           delete=False)
        pending = Path(temp.name)
        try:
            with temp:
                json.dump(rows, temp, ensure_ascii=False, indent=2)
            pending.replace(self.path)
        finally:
            pending.unlink(missing_ok=True)

    def list(self) -> list[dict]:
        with _LOCK:
            return self._read()

    def handle(self, text: str) -> str | None:
        line = " ".join(text.split()).lstrip("¿¡").rstrip(".?!")
        if line.lower() in {"temporizadores", "mis temporizadores", "lista mis temporizadores",
                            "ver temporizadores", "muestra mis temporizadores", "mis recordatorios"}:
            rows = self.list()
            now = time.time()
            return "\n".join(f"{_remaining(math.ceil(r['end'] - now))} · {r['label']} · {r['id']}"
                             for r in rows) or "No hay temporizadores."
        if match := _STOP.fullmatch(line):
            target = (match[1] or "").casefold()
            with _LOCK:
                rows = self._read()
                matches = [r for r in rows if not target or target == r["id"]]
                if target and not matches:
                    matches = [r for r in rows if target == r["label"].casefold()]
                if not matches:
                    return "No encontré ese temporizador."
                if len(matches) != 1:
                    return "Indica el identificador del temporizador que quieres cancelar."
                rows.remove(matches[0])
                self._save(rows)
                return f"Temporizador cancelado · {matches[0]['label']}"
        if match := _START.match(line):
            seconds, label = _parse(line[match.end():])
            with _LOCK:
                rows = self._read()
                key = secrets.token_hex(4)
                while any(r["id"] == key for r in rows):
                    key = secrets.token_hex(4)
                rows.append({"id": key, "label": label, "end": time.time() + seconds})
                self._save(rows)
            return (f"Temporizador de {_remaining(seconds)} · {label} · {key}\n"
                    "Mantén Mark abierto para recibir el aviso a tiempo.")
        return None
