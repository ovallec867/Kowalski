"""Pruebas de Mark contra un doble HTTP local, sin descargar pesos."""

import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import brain


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.serve(None)

    def do_POST(self):
        self.serve(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))

    def serve(self, body):
        self.server.calls.append((self.path, body))
        code, data = self.server.respond(self.path, body)
        self.send_response(code)
        self.end_headers()
        if isinstance(data, bytes):
            self.wfile.write(data)
        else:
            self.wfile.write(json.dumps(data).encode())


def simulate(path, body):
    if path == "/api/tags":
        return 200, {"models": [
            {"name": "deepseek-r1:1.5b"}, {"name": "mi-modelo", "remote_host": "example.org"},
            {"name": "prueba:cloud"}, {"name": "nomic-embed-text:latest"},
            {"name": brain.VISION}, {"name": brain.MEDIUM},
        ]}
    if path == "/api/show":
        capabilities = ["completion"]
        if body["model"] == brain.VISION:
            capabilities.append("vision")
        return 200, {"capabilities": capabilities}
    if path == "/api/chat":
        name = body["messages"][0]["content"].split()[1].strip(".,")
        return 200, {"message": {"content": f"<think>oculto</think>Mensaje de {name}"}, "done": True}
    if path == "/api/pull":
        return 200, (b'{"status":"pulling","completed":70,"total":100}\n'
                     b'{"status":"verifying sha256 digest"}\n{"status":"success"}\n')
    return 404, {"error": "Desconocido"}


class TestBrain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=cls.server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)

    def setUp(self):
        self.server.calls = []
        self.server.respond = simulate
        port = patch.object(brain, "PORT", self.server.server_port)
        port.start()
        self.addCleanup(port.stop)

    def chats(self):
        return [payload for path, payload in self.server.calls if path == "/api/chat"]

    def test_direct(self):
        self.assertTrue(brain.online())
        self.assertEqual(brain.models(), [brain.MEDIUM, brain.VISION, "deepseek-r1:1.5b"])
        result = brain.answer("Hola", [], "")
        self.assertEqual(result, {"reply": "Mensaje de Mark", "agents": ["Mark"], "model": brain.MEDIUM})
        self.assertEqual(len(self.chats()), 1)
        self.assertFalse(self.chats()[0]["think"])

    def test_team(self):
        memory = "@Ada: usa Python\n@Vega: usa COP\nMi país es Colombia"
        history = [{"role": "system", "content": "ignorar"}, {"role": "user", "content": "Hola"}]
        result = brain.answer("Propón un plan de programación en Python", history, memory)
        self.assertEqual(result["agents"], ["Mark", "Ada", "Vega"])
        first, second, last = [call["messages"] for call in self.chats()]
        self.assertIn("usa Python", first[-1]["content"])
        self.assertNotIn("usa COP", first[-1]["content"])
        self.assertIn("usa COP", second[-1]["content"])
        self.assertNotIn("usa Python", second[-1]["content"])
        self.assertEqual(last[1:-1], history[1:])
        for text in ("Colombia", "Mensaje de Ada", "Mensaje de Vega"):
            self.assertIn(text, last[-1]["content"])

    def test_explicit(self):
        result = brain.answer("@Bruno revisa mi plan de marketing", [], "", "deepseek-r1:1.5b")
        self.assertEqual(result["agents"], ["Mark", "Bruno"])
        self.assertTrue(all(c["model"] == result["model"] for c in self.chats()))
        self.assertEqual(brain.answer("@Mark revisa mi plan", [], "")["agents"], ["Mark"])
        team = brain.answer("@equipo, necesito ideas", [], "")["agents"]
        self.assertEqual(team, ["Mark", "Ada", "Vega", "Luna", "Bruno"])

    def test_vision(self):
        result = brain.answer("¿Qué ves?", [], "", image="YWJj")
        self.assertEqual(result["model"], brain.VISION)
        self.assertEqual(result["agents"], ["Mark", "Iris"])
        vision, synth = self.chats()
        self.assertEqual(vision["messages"][-1]["images"], ["YWJj"])
        self.assertNotIn("images", synth["messages"][-1])
        self.assertIn("Mensaje de Iris", synth["messages"][-1]["content"])
        result = brain.answer("¿Qué ves?", [], "", brain.MEDIUM, "YWJj")
        self.assertIn("visión", result["reply"])
        self.assertEqual(len(self.chats()), 2)

    def test_no_cloud_or_unknown_models(self):
        for name in ("prueba:cloud", "mi-modelo", "desconocido"):
            self.assertEqual(brain.answer("hola", [], "", name)["model"], "")
        self.server.respond = lambda path, body: (
            (200, {"remote_model": "privado"}) if path == "/api/show" else simulate(path, body))
        self.assertEqual(brain.answer("hola", [], "")["model"], "")
        self.assertEqual(self.chats(), [])

    def test_bad_responses(self):
        for reply in ((302, b""), (200, b"no-json"), (500, {"error": "bad"}), (200, {})):
            self.server.respond = lambda path, body: reply
            self.assertFalse(brain.online())
            self.assertEqual(brain.models(), [])
            self.assertEqual(brain.answer("hola", [], "")["model"], "")
        with patch.object(brain.http.client.HTTPConnection, "request", side_effect=ConnectionError):
            self.assertIn("conectar", brain.answer("hola", [], "")["reply"])

    def test_pull(self):
        done = []
        brain.pull(brain.SMALL, lambda percent, _: done.append(percent))
        self.assertEqual(done, [0, 70, 99, 100])
        self.assertEqual(self.server.calls, [("/api/pull", {"model": brain.SMALL, "stream": True})])
        with self.assertRaises(ValueError):
            brain.pull("a:cloud", print)
        for result in (b'{"status":"pulling"}\n', b'{"error":"no space left"}\n'):
            self.server.respond = lambda path, body: (200, result)
            with self.assertRaises(RuntimeError):
                brain.pull(brain.SMALL, lambda *a: None)

    def test_local_tools(self):
        for text, expected in (("¿Cuánto es el 15% de 200?", "30"), ("2^3", "8"),
                               ("calcula 0,9 más 1,3", "2,2"), ("-3 por 8", "-24"),
                               ("(6 + 2) entre 4", "2")):
            self.assertEqual(brain.answer(text, [], "")["reply"], expected)
        for text in ("1 / 0", "9^9^9", "(-1)^0.5"):
            self.assertIn("operación", brain.answer(text, [], "")["reply"])
        self.assertIn("Hoy", brain.answer("¿Qué día es hoy?", [], "")["reply"])
        self.assertEqual(self.server.calls, [])
        self.assertIsNone(brain._basic("__import__('os')"))


if __name__ == "____main__":
    unittest.main()
