"""Vistas efímeras en puertos de loopback distintos del origen privado de Mark."""
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import threading
from urllib.parse import quote, unquote

_VIEW = Path(__file__).resolve().parent / "viewer"
_TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
          ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
          ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf", ".json": "application/json",
          ".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
          ".avif": "image/avif", ".gif": "image/gif", ".ico": "image/x-icon", ".svg": "image/svg+xml",
          ".mp4": "video/mp4", ".webm": "video/webm", ".mp3": "audio/mpeg", ".txt": "text/plain"}
_BASE = "default-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'; "
_TRUSTED = _BASE + "frame-ancestors 'none'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self'"


def _outline(paths, files):
    """Índice orientativo de declaraciones. No importa ni interpreta los módulos."""
    patterns = {
        "py": rb"^(?:async +)?(?:def|class) +([a-zA-Z][a-zA-Z0-9_]{0,63})\b",
        "js": rb"^(?:export +)?(?:async +)?(?:function|class) +([a-zA-Z][a-zA-Z0-9_]{0,63})\b",
    }
    result = {}
    remaining = 4 * 1024 * 1024
    for i, path in enumerate(paths):
        if len(result) >= 120 or remaining <= 0:
            break
        ext = path.rsplit(".", 1)[-1].lower()
        if ext not in ("py", "js", "ts", "jsx", "tsx"):
            continue
        source = files[path][:min(remaining, 65536)]
        remaining -= len(source)
        pattern = patterns["py" if ext == "py" else "js"]
        names = list(dict.fromkeys(re.findall(pattern, source, re.M)))[:20]
        if names:
            result[i] = [n.decode("ascii") for n in names]
    return result


class _Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def log_message(self, *_):
        pass

    def respond(self, data=b"", mime="application/json", policy=_TRUSTED, status=200, asset=False):
        if isinstance(data, dict):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Security-Policy", policy)
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=(), display-capture=(), usb=()")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        if asset:
            self.send_header("Access-Control-Allow-Origin", "null")
        else:
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        s = self.server
        if self.headers.get("Host") != s.host:
            return self.respond(status=403)
        if s.guide:
            if self.path.startswith(s.prefix):
                return self.guide(self.path[len(s.prefix):])
            return self.respond(status=404)
        if self.path == s.prefix:
            # El documento de nivel superior es nuestro. El código del sitio queda en un origen opaco.
            page = ('<!doctype html><html lang="es"><meta charset="utf-8">'
                    '<meta name="viewport" content="width=device-width,initial-scale=1">'
                    '<title>Kowalski · '+html.escape(s.name)+'</title>'
                    '<style>body{margin:0;background:#14141b;color:#dfd9fd;font:13px system-ui}'
                    'header{height:40px;line-height:40px;padding:0 16px;white-space:nowrap;overflow:hidden;'
                    'text-overflow:ellipsis}iframe{display:block;border:0;width:100%;height:calc(100dvh - 40px);'
                    'background:white}</style><header>Vista local · '+html.escape(s.name)+'</header>'
                    '<iframe sandbox="allow-scripts" referrerpolicy="no-referrer" title="Página del proyecto" '
                    'src="/'+quote(s.entry)+'"></iframe></html>')
            return self.respond(page.encode(), _TYPES[".html"], _BASE + "frame-ancestors 'none'; frame-src 'self'; style-src 'unsafe-inline'")
        name = unquote(self.path.split("?", 1)[0][1:])
        if not name or name.endswith("/"):
            name += "index.html"
        suffix = Path(name).suffix.lower()
        if name not in s.files or suffix not in _TYPES:
            return self.respond(status=404)
        # Evita que el código del sitio se ejecute como documento superior o como worker.
        if self.headers.get("Sec-Fetch-Dest") in ("document", "serviceworker", "sharedworker", "worker"):
            return self.respond(status=403)
        origin = s.origin
        policy = (_BASE + f"sandbox allow-scripts; frame-ancestors {origin}; script-src {origin} 'unsafe-inline'; "
                  f"style-src {origin} 'unsafe-inline'; font-src {origin} data:; img-src {origin} data: blob:; "
                  f"media-src {origin} blob:; connect-src {origin}; worker-src 'none'")
        return self.respond(s.files[name], _TYPES[suffix], policy, asset=True)

    def guide(self, name):
        s = self.server
        if name in ("", "guide.css", "guide.js", "inter.woff2"):
            path = _VIEW / (name or "guide.html")
            if name == "inter.woff2":
                path = _VIEW.parent / "web" / name
            return self.respond(path.read_bytes(), _TYPES[path.suffix])
        if name == "project":
            return self.respond(dict(name=s.name, paths=s.paths, forms=s.forms, outline=s.outline))
        if name.startswith("files/") and name[6:].isdigit() and len(name) < 12:
            index = int(name[6:])
            if index < len(s.paths):
                content = s.files[s.paths[index]]
                if b"\0" in content[:4096]:
                    return self.respond(dict(text="Archivo binario. No se ejecuta ni se muestra.", binary=True))
                return self.respond(dict(text=content[:180000].decode("utf-8", "replace"), truncated=len(content)>180000))
        return self.respond(status=404)

    def do_POST(self):
        s = self.server
        if (not s.guide or not s.forms or self.headers.get("Host") != s.host
                or self.headers.get("Origin") != s.origin or self.path != s.prefix+"run"
                or self.headers.get_content_type() != "application/json"):
            return self.respond(status=403)
        try:
            size = int(self.headers.get("Content-Length", "-1"))
            if not 0 < size <= 16384:
                raise ValueError
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict) or payload.get("confirm") is not True:
                raise ValueError
        except (ValueError, RecursionError):
            return self.respond({"error": "Revisa los datos y confirma la ejecución."}, status=400)
        import repo_forms
        try:
            result = repo_forms.invoke(s.files, payload.get("name"), payload.get("args"))
        except (RuntimeError, ValueError) as exc:
            return self.respond({"error": str(exc)}, status=400)
        except Exception:
            return self.respond({"error": "No pude ejecutar el ejemplo."}, status=500)
        self.respond(dict(result=result))


class Viewer:
    def __init__(self, item, files):
        guide = item["kind"] == "guide"
        forms = []
        if guide and not item["binary"]:
            import repo_forms
            forms = repo_forms.forms(files)
        server = self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        server.files, server.guide, server.forms = files, guide, forms
        server.name, server.entry = item["name"], item["entry"]
        server.paths = sorted(files, key=lambda path: (
            not path.rsplit("/", 1)[-1].lower().startswith("readme"), path.count("/"), path.lower()))
        if guide:
            server.outline = _outline(server.paths, files)
        server.host = f"127.0.0.1:{server.server_port}"
        server.origin = "http://" + server.host
        server.prefix = "/" + secrets.token_urlsafe(24) + "/"
        self.url = server.origin + server.prefix
        threading.Thread(target=server.serve_forever, args=(.1,), daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
