"""Una sola isla de escritorio por servidor. El reproductor sigue en el navegador."""
from collections import deque
import json
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time


_WINDOW = Path(__file__).resolve().with_name("island_window.py")
_STARTUP = 4.0
_HEARTBEAT = 15.0
_GRACE = 0.8
_UNAVAILABLE = ("No pude abrir la isla de escritorio. Comprueba que tengas un escritorio gráfico "
                "y Python con Tkinter. Puedes seguir usando el reproductor de Mark.")


def _playback(data):
    # La ventana recibe solo datos de presentación, sin la sesión, enlaces ni órdenes del cliente.
    title, state = data.get("title"), data.get("state")
    if not isinstance(title, str) or len(title) > 500:
        raise ValueError("Revisa el título del vídeo.")
    if state not in ("loading", "playing", "paused", "ended", "blocked", "error", "waiting",
                     "idle", "listening", "working", "authorize", "retry"):
        raise ValueError("Estado de reproducción desconocido.")
    title = "".join(ch for ch in " ".join(title.split()) if ch.isprintable())
    result = {"title": title, "state": state}
    if data.get("mic") is True:
        result["mic"] = True
    for name in ("time", "duration"):
        number = data.get(name)
        if type(number) not in (int, float) or not 0 <= number < 10**9:
            raise ValueError("Revisa los tiempos del reproductor.")
        result[name] = float(number)
    return result


class _Window:
    def __init__(self):
        self.session = secrets.token_urlsafe(32)
        self.condition = threading.Condition()
        self.ready = self.stopped = False
        self.events = deque(maxlen=32)
        self.pending = None
        self.deadline = time.monotonic() + _STARTUP
        self.process = subprocess.Popen(
            [sys.executable, "-I", "-X", "utf8", str(_WINDOW)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.monitor = threading.Thread(target=self._watch, daemon=True)
        self.monitor.start()

    def wait_ready(self):
        with self.condition:
            self.condition.wait_for(lambda: self.ready or self.stopped, timeout=_STARTUP)
            return self.ready and not self.stopped

    def sync(self, playback):
        with self.condition:
            if self.stopped or time.monotonic() >= self.deadline:
                self.stop()
                return {"closed": True, "events": []}
            self.deadline = time.monotonic() + _HEARTBEAT
            # Si Tk tarda en leer, el siguiente envío sustituye al anterior.
            self.pending = playback
            self.condition.notify_all()
            events = list(self.events)
            self.events.clear()
            return {"closed": False, "events": events}

    def stop(self):
        with self.condition:
            self.stopped = True
            self.pending = None
            self.events.clear()
            self.condition.notify_all()

    def _read(self):
        try:
            with self.process.stdout as stream:
                while line := stream.readline(256):
                    message = json.loads(line)
                    if not isinstance(message, dict):
                        break
                    event = message.get("event")
                    with self.condition:
                        if self.stopped or event == "close":
                            break
                        if not self.ready and event == "ready":
                            self.ready = True
                            self.deadline = time.monotonic() + _HEARTBEAT
                            self.condition.notify_all()
                        elif self.ready and event in ("toggle", "back", "forward", "mic"):
                            self.events.append(event)
        except (OSError, ValueError):
            pass
        finally:
            self.stop()

    def _write(self):
        try:
            with self.process.stdin as stream:
                while True:
                    with self.condition:
                        self.condition.wait_for(lambda: self.stopped or self.pending is not None)
                        message = self.pending
                        self.pending = None
                    line = json.dumps(message or {"close": True}, ensure_ascii=False)
                    stream.write((line + "\n").encode("utf-8"))
                    stream.flush()
                    if message is None:
                        return
        except (OSError, ValueError):
            self.stop()

    def _watch(self):
        # El vigilante sigue activo incluso si se bloquea una tubería del proceso gráfico.
        reader = threading.Thread(target=self._read, daemon=True)
        writer = threading.Thread(target=self._write, daemon=True)
        reader.start()
        writer.start()
        with self.condition:
            while not self.stopped:
                remaining = self.deadline - time.monotonic()
                if remaining <= 0:
                    self.stop()
                    break
                self.condition.wait(remaining)
        try:
            self.process.wait(timeout=_GRACE)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        reader.join()
        writer.join()

    def close(self):
        self.stop()
        self.monitor.join(timeout=_GRACE + 0.5)


class DesktopIsland:
    def __init__(self):
        self._lock = threading.Lock()
        self._window = None

    def request(self, payload):
        if not isinstance(payload, dict) or payload.get("op") not in ("open", "sync", "close"):
            raise ValueError("Operación de la isla desconocida.")
        op = payload["op"]
        if op == "open":
            with self._lock:
                if self._window and self._window.monitor.is_alive():
                    raise ValueError("Ya hay una isla de escritorio abierta. Ciérrala antes de abrir otra.")
                try:
                    self._window = window = _Window()
                except (OSError, subprocess.SubprocessError):
                    raise RuntimeError(_UNAVAILABLE) from None
            if not window.wait_ready():
                window.close()
                raise RuntimeError(_UNAVAILABLE)
            return {"session": window.session}

        session = payload.get("session")
        if not isinstance(session, str) or not session or not session.isascii():
            raise ValueError("Falta la sesión de la isla.")
        with self._lock:
            window = self._window
        if window is None or not secrets.compare_digest(session, window.session):
            # Una pestaña antigua nunca puede cerrar ni leer la ventana de otra.
            return {"closed": True, "events": []}
        if op == "close":
            window.close()
            return {"closed": True}
        return window.sync(_playback(payload))

    def close(self):
        with self._lock:
            window = self._window
        if window:
            window.close()
