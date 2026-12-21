"""Kowalski. Aplicación local de Mark para una sola persona."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import actions
import task_chat
import everyday
import brain
from memory import Memory
from memory_map import graph
from repositories import Repositories, chat_link
from registry import Registry
from timers import Timers
from island_bridge import DesktopIsland
from island_player import PlayerServer
from music import playback_control
import voice

WEB = Path(__file__).resolve().parent / "web"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css", ".woff2": "font/woff2", ".svg": "image/svg+xml"}


def field(data, name, limit=1000):
    value = data.get(name, "")
    if not isinstance(value, str) or len(value) > limit or "\0" in value:
        raise ValueError(f"El campo {name} no es válido o supera {limit} caracteres.")
    return value.strip()


def folder(value):
    path = Path(value).expanduser()
    if not path.is_absolute() or not path.is_dir() or path == Path(path.anchor):
        raise ValueError(f"Elige una carpeta existente con su ruta completa: {value}")
    return path.resolve()


def select_directory():
    # Tk debe ejecutarse en el hilo principal en macOS.
    script = ("from tkinter import Tk,filedialog; root=Tk(); root.withdraw(); "
              "print(filedialog.askdirectory(mustexist=True)); root.destroy()")
    try:
        return subprocess.check_output(
            [sys.executable, "-I", "-X", "utf8", "-c", script], timeout=120,
            stderr=subprocess.DEVNULL).decode().strip()
    except (OSError, subprocess.SubprocessError):
        raise ValueError("No hay selector gráfico disponible. Pega la ruta completa.") from None


class Mark:
    def __init__(self, home):
        self.home = home.resolve()
        self.home.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.inference = threading.Lock()
        self.installation = threading.Lock()
        self.pending = {}
        self.download = {}
        self.catalog = Registry(self.home)
        self.repositories = Repositories(self.home, self.catalog)
        self.speech = voice.Speech(self.home)
        self.timers = Timers(self.home / "timers.json")
        self.island = DesktopIsland()
        self.settings = self.home / "config.json"
        for directory in ("Memoria", "Archivos"):
            (self.home / directory).mkdir(mode=0o700, exist_ok=True)
        default = {"vault": str(self.home / "Memoria"), "folder": str(self.home / "Archivos"),
                   "journal": False, "model": ""}
        self.warning = ""
        try:
            self.configure(json.loads(self.settings.read_text("utf-8")) if self.settings.exists()
                           else default, save=not self.settings.exists())
        except (OSError, ValueError, TypeError, AttributeError):
            self.configure(default, save=False)
            self.warning = "Configuración inaccesible. Uso las carpetas iniciales. Revisa los ajustes."

    def configure(self, data, save=True):
        vault = folder(field(data, "vault", 4096))
        work = folder(field(data, "folder", 4096))
        model = field(data, "model", 180)
        protected = (WEB.parent, vault / "Kowalski", voice.ENGINE, voice.MODEL)
        if (any(work == path or path in work.parents for path in protected)
                or work == self.home or self.home in work.parents and work != self.home / "Archivos"):
            raise ValueError("Usa una carpeta de trabajo distinta de los datos internos.")
        config = dict(vault=str(vault), folder=str(work), journal=data.get("journal") is True,
                      model=model)
        with self.lock:
            memory = Memory(vault, self.catalog.agent_names)
            if save and hasattr(self, "config") and str(vault) != self.config["vault"]:
                memory.overview()
            if save:
                with tempfile.NamedTemporaryFile("w", dir=self.home, encoding="utf8", delete=False) as f:
                    json.dump(config, f, ensure_ascii=False, indent=2)
                Path(f.name).replace(self.settings)
            self.memory, self.work, self.config = memory, work, config
            self.warning = ""
            self.pending.clear()

    def state(self):
        with self.lock:
            stamp = self.memory.task_stamp()
            memory = self.memory.overview(tolerate_errors=True)
            warning = memory.get("tasks_error") or memory.get("notes_error") or self.warning
            return {**memory, "task_stamp": stamp, "config": self.config, "warning": warning,
                    "timers": self.timers.list(), "download": self.download}

    def pull(self, model):
        if model not in (brain.SMALL, brain.MEDIUM, brain.VISION):
            raise ValueError("Elige un modelo de la lista.")
        def progress(percent, status, running=True):
            self.download = dict(model=model, percent=percent, status=status, running=running)

        def run():
            try:
                brain.pull(model, progress)
                progress(100, "Modelo instalado", False)
            except Exception as exc:
                progress(0, str(exc), False)

        with self.lock:
            if self.download.get("running"):
                raise ValueError("Ya se está descargando un modelo.")
            progress(0, "Conectando")
            threading.Thread(target=run, daemon=True).start()
            return self.download

    def decide(self, data):
        with self.lock:
            entry = self.pending.pop(field(data, "id"), None)
            if not entry or entry[0] < time.monotonic():
                raise ValueError("La propuesta caducó o ya se resolvió. Vuelve a pedirla.")
            work = self.work
        if data.get("approve") is not True:
            return {"reply": "Acción cancelada."}
        if data.get("playback") == "island":
            media = actions.youtube_media(entry[1])
            if not media:
                raise ValueError("La isla solo admite vídeos de YouTube.")
            reply = ("Estoy cargando el vídeo. Si no empieza solo, pulsa Reproducir." if media["videoId"] else
                     "No pude identificar el primer vídeo. Abre los resultados y pega aquí el enlace que prefieras.")
            return {"reply": reply, "media": media}
        if entry[1]["action"] == "delete_task":
            with self.lock:
                if self.memory is not entry[2]:
                    raise ValueError("La bóveda cambió. Pide de nuevo la acción.")
                task = self.memory.tasks.mutate({**entry[1], "op": "delete", "confirm": True})
                return {"reply": "Tarea eliminada · " + task["text"]}
        return {"reply": actions.execute(entry[1], work)}

    def _proposal(self, proposal, memory):
        with self.lock:
            now = time.monotonic()
            self.pending = {k: v for k, v in self.pending.items() if v[0] > now}
            if len(self.pending) >= 32:
                raise ValueError("Hay demasiadas acciones pendientes. Espera tres minutos.")
            key = secrets.token_urlsafe(24)
            self.pending[key] = (now + 180, proposal, memory)
            result = {"reply": proposal["summary"], "confirm": key, "operation": proposal["action"]}
            if actions.is_youtube_media(proposal):
                result["mediaChoice"] = True
            return result

    def chat(self, data):
        text = field(data, "text", 12000)
        if not text:
            raise ValueError("Escribe o dicta un mensaje.")
        image = field(data, "image", 4000000)
        if image and not base64.b64decode(image, validate=True).startswith(b"\xff\xd8\xff"):
            raise ValueError("Necesito una imagen JPEG.")
        history = data.get("history", [])
        if not isinstance(history, list) or not all(isinstance(x, dict) for x in history):
            raise ValueError("Historial no válido.")
        lead = self.catalog.lead_name()
        prefix = rf"^(?:(?:oye|bueno|hey)[, ]+)?(?:mark|marc|kowalski|{re.escape(lead)})[,: ]+"
        command = re.sub(prefix, "", text, flags=re.I)
        result = {}
        with self.lock:
            memory, config = self.memory, self.config
            # El micrófono de escritorio solo admite controles y pedidos musicales.
            # Nunca delegar este turno al modelo, notas, tareas o aplicaciones.
            if data.get("musicOnly") is True:
                if control := playback_control(command):
                    return {"reply": control[1], "playbackControl": control[0]}
                proposal = actions.plan(command, self.work, music_only=True)
                if not proposal or proposal["action"] != "youtube":
                    raise ValueError("Prueba «Reproduce El Rey de Vicente Fernández».")
                return self._proposal(proposal, memory)
            if not image:
                command = everyday.normalize(command)
                link = chat_link(command)
                receipt = {}
                if link is not None:
                    result = {"reply": ("Voy a revisar el proyecto. Podrás elegir un agente antes de instalarlo."
                                        if link else "Aquí tienes tu biblioteca de repositorios."),
                              "repository": link}
                elif control := playback_control(command):
                    result = {"reply": control[1], "playbackControl": control[0]}
                elif brain._plain(command) in ("mis recordatorios", "ver mis recordatorios", "mis avisos", "que recordatorios tengo"):
                    result = {"reply": everyday.alerts(memory.tasks.list(), self.timers.list()),
                              "receipt": {"kind": "alerts"}}
                elif brain._plain(command) in ("hola", "buenas", "buenos dias", "buenas tardes", "buenas noches", "hola mark"):
                    result = {"reply": f"¡Hola! Soy {lead}. ¿Qué hacemos hoy? Puedo guardar una idea o ayudarte a organizar el día.",
                              "receipt": {"kind": "help"}}
                elif brain._plain(command) in ("ayuda", "que puedes hacer", "que sabes hacer", "como empiezo", "como funciona"):
                    result = {"reply": "Puedo guardar ideas, organizar tus tareas y avisarte a la hora que elijas. "
                               "Prueba a decir «Recuérdame mañana a las 9 llamar a mamá».", "receipt": {"kind": "help"}}
                elif prompt := everyday.form_prompt(command):
                    result = prompt
                elif task := everyday.reminder(command):
                    item = memory.tasks.mutate({"op": "create", "task": task})
                    day, month, year = reversed(item["due"].split("-"))
                    result = {"reply": f'Recordatorio guardado · {item["text"]}\n{day}/{month}/{year} a las {item["time"]}. '
                               'Mantén la página abierta para recibir el aviso.',
                               "receipt": {"kind": "task", "id": item["id"], "created": True}}
                elif reply := self.timers.handle(command):
                    result = {"reply": reply, "receipt": {"kind": "timers"}}
                elif reply := memory.handle(command, receipt):
                    result = {"reply": reply}
                    if receipt:
                        result["receipt"] = receipt
                elif proposal := task_chat.deletion(memory.tasks, command) or actions.plan(command, self.work):
                    result = self._proposal(proposal, memory)
        if not result:
            if not self.inference.acquire(blocking=False):
                raise ValueError("El modelo está ocupado. Espera a que termine su respuesta.")
            try:
                context = memory.context(text) + self.repositories.context(text)
                result = self.catalog.answer(text, history, context, config["model"], image)
                if result.get("unavailable"):
                    result["receipt"] = {"kind": "setup"}
            finally:
                self.inference.release()
        if config["journal"]:
            try:
                memory.journal("user", text)
                memory.journal("assistant", result["reply"])
            except (ValueError, OSError):
                result["warning"] = "No pude registrar el intercambio en el diario."
        return result

    def install_voice(self):
        if not self.installation.acquire(blocking=False):
            raise ValueError("Ya estoy instalando el dictado local.")
        try:
            subprocess.run([sys.executable, "-I", str(Path(voice.__file__).resolve()), "--install"],
                           check=True, timeout=600, stdin=subprocess.DEVNULL)
            return {"voice": voice.available()}
        except (OSError, subprocess.SubprocessError):
            raise RuntimeError("No pude instalar el dictado. Revisa la terminal y VOICE.md.") from None
        finally:
            self.installation.release()

    def dispatch(self, route, data):
        if route == "/api/island":
            return self.island.request(data)
        if route == "/api/state":
            return self.state()
        if route == "/api/memory/map":
            vault = self.memory.root.parent
            if data.get("vault", str(vault)) != str(vault):
                raise ValueError("La bóveda cambió. Vuelve a cargar la página.")
            return graph(vault)
        if route == "/api/repositories/opinion":
            if not self.inference.acquire(blocking=False):
                raise ValueError("Espera a que el modelo termine su respuesta.")
            try:
                return self.repositories.opinion(field(data, "id"))
            finally:
                self.inference.release()
        if route == "/api/repositories" or route.startswith("/api/repositories/"):
            return self.repositories.request(route.removeprefix("/api/repositories"), data)
        if route == "/api/tasks/watch":
            with self.lock:
                if (data.get("stamp") == self.memory.task_stamp()
                        and data.get("vault") == self.config["vault"]):
                    return {"unchanged": True}
                return self.state()
        if route == "/api/tasks":
            with self.lock:
                if data.get("vault", self.config["vault"]) != self.config["vault"]:
                    raise ValueError("La bóveda cambió. Revisa la lista antes de guardar.")
                item = self.memory.tasks.mutate(data)
                return {**self.state(), "changed": item["id"]}
        if route == "/api/catalog":
            return self.catalog.snapshot()
        if route == "/api/catalog/agent":
            return self.catalog.save_agent(data)
        if route == "/api/catalog/agent/delete":
            return self.catalog.delete_agent(data)
        if route == "/api/catalog/model":
            return self.catalog.save_model(data)
        if route == "/api/speech":
            return self.speech.snapshot()
        if route == "/api/speech/save":
            return self.speech.save(data)
        if route == "/api/speech/test":
            return self.speech.synthesize(field(data, "text", 1600), field(data, "local", 32))
        if route == "/api/speech/install" and data.get("install") is True:
            return self.speech.install()
        if route == "/api/system":
            try:
                installed = brain._catalog()
                online = True
            except brain._OllamaError:
                installed, online = [], False
            catalog_warning = ""
            try:
                snapshot = self.catalog.snapshot(installed)
            except (ValueError, OSError):
                snapshot = {"agents": brain.default_agents(), "models": []}
                catalog_warning = "Revisa catalog.json. Las órdenes locales siguen disponibles."
            main = next(agent for agent in snapshot["agents"] if agent["id"] == "mark")
            selected = main["model"] or self.config["model"]
            enabled = [item for item in snapshot["models"] if item["active"]]
            if selected:
                profile = next((m for m in enabled if m["id"] == selected or
                                (m["provider"] == "ollama" and m["model"] == selected)), None)
            else:
                profile = next((m for tag in installed for m in enabled
                                if m["provider"] == "ollama" and m["model"] == tag), None)
            display = profile["name"] if profile else ("Modelo inactivo" if selected else "")
            mode = "basic"
            if profile and profile["provider"] == "openai":
                mode = "external"
            elif profile and profile["model"] in installed:
                mode = "local"
            elif selected or installed:
                mode = "unavailable"
            return dict(online=online, mode=mode, models=installed, voice=voice.available(),
                        agent_name=main["name"], model_name=display, warning=catalog_warning,
                        ffmpeg=bool(shutil.which("ffmpeg")), choices=[brain.SMALL, brain.MEDIUM, brain.VISION])
        if route == "/api/settings":
            self.configure(data)
            return self.state()
        if route == "/api/browse":
            return {"path": select_directory()}
        if route == "/api/install-voice" and data.get("install") is True:
            return self.install_voice()
        if route == "/api/voice":
            return {"text": voice.transcribe(base64.b64decode(field(data, "audio", 1920000), validate=True))}
        if route == "/api/pull":
            return self.pull(field(data, "model"))
        if route == "/api/chat":
            return self.chat(data)
        if route == "/api/decide":
            return self.decide(data)
        if route == "/api/organize":
            with self.lock:
                if data.get("vault", self.config["vault"]) != self.config["vault"]:
                    raise ValueError("Cambió tu carpeta de memoria. Actualiza antes de guardar.")
                text = field(data, "text", 2000)
                message = self.timers.handle(text) or self.memory.handle(text)
                if not message:
                    raise ValueError("No reconocí esa orden.")
                return {**self.state(), "reply": message}
        raise ValueError("Petición desconocida.")


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, *_):
        pass  # No registrar datos de las conversaciones ni direcciones.

    def send_body(self, code, content, mime="application/json; charset=utf-8"):
        if isinstance(content, dict):
            content = json.dumps(content).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; "
                         f"frame-src {self.server.player.origin}; "
                         "img-src 'self' data: blob:; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; "
                         "form-action 'none'; object-src 'none'; style-src 'self' 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host:
            return self.send_body(403, {})
        name = "index.html" if self.path == "/" else self.path[1:]
        if re.fullmatch(r"[\w-]+\.\w+", name):
            asset = WEB / name
            if asset.suffix in TYPES and asset.is_file():
                return self.send_body(200, asset.read_bytes(), TYPES[asset.suffix])
        self.send_body(404, {})

    def do_POST(self):
        if (self.headers.get("Host") != self.server.host or
                self.headers.get("Origin") != "http://" + self.server.host or
                not secrets.compare_digest(self.headers.get("X-Mark", "").encode(), self.server.token.encode())):
            return self.send_body(403, {"error": "Sesión cerrada. Abre el enlace de la terminal de Mark."})
        try:
            size = int(self.headers.get("Content-Length", "-1"))
            if not 0 < size <= 4400000 or self.headers.get_content_type() != "application/json":
                raise ValueError("Tamaño o tipo de petición no admitido.")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("Petición no válida.")
            result = self.server.mark.dispatch(self.path, data)
            if self.path == "/api/decide" and result.get("media", {}).get("videoId"):
                self.server.player.start()
                result["media"]["player"] = self.server.player.origin
        except UnicodeError:
            return self.send_body(400, {"error": "Revisa la codificación UTF-8 de los datos."})
        except (ValueError, RuntimeError) as exc:
            return self.send_body(400, {"error": str(exc)})
        except OSError:
            return self.send_body(500, {"error": "Revisa los permisos y el espacio de almacenamiento."})
        except Exception as exc:
            print("Error interno:", type(exc).__name__, file=sys.stderr)
            return self.send_body(500, {"error": "Error interno de Mark. Revisa el terminal."})
        self.send_body(200, result)


class LocalServer(ThreadingHTTPServer):
    def server_close(self):
        if hasattr(self, "player"):
            self.player.close()
        if hasattr(self, "mark"):
            self.mark.island.close()
        super().server_close()


def create_server(home, port):
    app = Mark(home)
    server = LocalServer(("127.0.0.1", port), Handler)
    server.host = "127.0.0.1:" + str(server.server_port)
    try:
        server.player = PlayerServer("http://" + server.host)
    except OSError:
        server.server_close()
        raise
    server.token = secrets.token_urlsafe(32)
    server.mark = app
    return server


def main():
    parser = argparse.ArgumentParser(description="Mark · Kowalski")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--home", type=Path, default=Path.home() / ".kowalski")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    try:
        server = create_server(args.home, args.port)
    except OSError as exc:
        sys.exit(f"No pude iniciar Mark ({exc}). Si ya está abierto usa su ventana o indica otro --port.")
    child = None
    if shutil.which("ollama") and not brain.online():
        try:
            child = subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                     env={**os.environ, "OLLAMA_HOST": "127.0.0.1:11434",
                                          "OLLAMA_NO_CLOUD": "1"})
            for i in range(20):
                if brain.online() or child.poll() is not None:
                    break
                time.sleep(.15)
        except OSError:
            print("Ollama no pudo arrancar. Las órdenes locales siguen disponibles.")
    url = f"http://{server.host}/#{server.token}"
    print(f"Mark · Abre este enlace privado en tu equipo. No lo compartas.\n{url}\n"
          "Para cerrar, pulsa Ctrl+C.", flush=True)
    if not args.no_browser:
        threading.Timer(.4, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        server.mark.repositories.close()
        if child and child.poll() is None:
            child.terminate()


if __name__ == "__main__":
    main()
