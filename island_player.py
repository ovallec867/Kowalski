"""Origen aislado para el reproductor oficial de YouTube, sin la sesión de Mark."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import threading

_PLAYER = Path(__file__).resolve().parent / "player"


class _PlayerHandler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def log_message(self, *_):
        pass

    def do_GET(self):
        if self.headers.get_all("Host") != [self.server.host]:
            return self._send(403)
        if self.path == "/":
            self._send(200, self.server.page, "text/html")
        elif self.path == "/player.js":
            self._send(200, self.server.script, "text/javascript")
        else:
            self._send(404)

    def _send(self, status, body=b"", mime="text/plain"):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=(), display-capture=(), usb=()")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; base-uri 'none'; form-action 'none'; worker-src 'none'; "
                         f"frame-ancestors {self.server.parent}; style-src 'unsafe-inline'; "
                         "script-src 'self' https://www.youtube.com https://s.ytimg.com; "
                         "frame-src https://www.youtube-nocookie.com https://www.youtube.com")
        self.end_headers()
        self.wfile.write(body)


class PlayerServer(ThreadingHTTPServer):
    """Reserva el puerto para la política de Mark. Solo escucha tras una aprobación."""

    def __init__(self, parent_origin):
        match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})", parent_origin)
        if not match or int(match[1]) > 65535:
            raise ValueError("El reproductor requiere un origen local de Mark.")
        self.parent = parent_origin.removesuffix(":80")
        self._lock = threading.Lock()
        self._started = False
        self._closed = False
        super().__init__(("127.0.0.1", 0), _PlayerHandler, bind_and_activate=False)
        try:
            self.server_bind()
        except OSError:
            self.server_close()
            raise
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = "http://" + self.host

    def start(self):
        with self._lock:
            if self._closed:
                raise RuntimeError("El reproductor de Mark está cerrado.")
            if not self._started:
                self.page = (_PLAYER / "index.html").read_bytes().replace(b"__MARK_ORIGIN__", self.parent.encode())
                self.script = (_PLAYER / "player.js").read_bytes()
                self.server_activate()
                threading.Thread(target=self.serve_forever, args=(.1,), daemon=True).start()
                self._started = True

    def close(self):
        with self._lock:
            if not self._closed:
                self._closed = True
                if self._started:
                    self.shutdown()
                self.server_close()
