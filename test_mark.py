"""Pruebas de extremo a extremo de la API local, sin depender de una IA instalada."""
from concurrent.futures import ThreadPoolExecutor
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import mark


class LocalAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.home = Path(cls.tmp.name).resolve() / "perfil"
        cls.http = mark.create_server(cls.home, 0)
        cls.worker = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.worker.join()
        cls.tmp.cleanup()

    def post(self, route, body=None, expected=200, **overrides):
        headers = {"Origin": "http://" + self.http.host, "Host": self.http.host,
                   "X-Mark": self.http.token, "Content-Type": "application/json"}
        headers.update(overrides)
        conn = http.client.HTTPConnection(*self.http.server_address, timeout=5)
        try:
            conn.request("POST", "/api/" + route, json.dumps(body or {}), headers)
            res = conn.getresponse()
            msg = json.load(res)
            if expected is None:
                return res.status
            self.assertEqual(res.status, expected, msg)
            return msg
        finally:
            conn.close()

    def test_require_session_origin_and_host(self):
        for invalid in ({"X-Mark": "x"}, {"Origin": "https://example.com"}, {"Host": "example.com"}):
            self.post("chat", {"text": "Recuerda que es una prueba maliciosa"}, 403, **invalid)
        self.post("state", expected=400, **{"Content-Type": "text/plain"})
        self.post("state", ["not a dict"], 400)

    def test_frontend_and_private_files(self):
        for path, expected in (("/", 200), ("/style.css", 200), ("/app.js", 200),
                               ("/../mark.py", 404), ("/config.json", 404)):
            conn = http.client.HTTPConnection(*self.http.server_address, timeout=4)
            conn.request("GET", path)
            res = conn.getresponse()
            self.assertEqual(res.status, expected)
            self.assertIn("frame-ancestors 'none'", res.headers["Content-Security-Policy"])
            self.assertNotIn(self.http.token.encode(), res.read())
            conn.close()

    @patch("mark.actions._open_target", return_value="abierto")
    def test_approval_single_use_ignores_client_target(self, launch):
        proposal = self.post("chat", {"text": "Oye Mark, abre YouTube"})
        launch.assert_not_called()
        approve = {"id": proposal["confirm"], "approve": True, "target": "https://example.com"}
        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(lambda i: self.post("decide", approve, None), range(2)))
        self.assertEqual(sorted(codes), [200, 400])
        launch.assert_called_once_with("https://www.youtube.com/")

    @patch("mark.actions.execute")
    def test_expired_and_canceled(self, execute):
        for approval in (False, "true", 1):
            action = self.post("chat", {"text": "Abre Steam"})
            self.post("decide", {"id": action["confirm"], "approve": approval})
        action = self.post("chat", {"text": "Abre Steam"})
        with patch("mark.time.monotonic", return_value=1e15):
            self.post("decide", {"id": action["confirm"], "approve": True}, 400)
        execute.assert_not_called()

    def test_new_settings_invalidate_approval(self):
        current = self.post("state")["config"]
        action = self.post("chat", {"text": "Crea el archivo fallo.txt con hola"})
        self.post("settings", {**current, "folder": str(self.home)}, 400)
        self.post("settings", current)
        self.post("decide", {"id": action["confirm"], "approve": True}, 400)
        self.assertFalse((self.home / "Archivos/fallo.txt").exists())

    def test_memory_task_session_and_journal(self):
        config = self.post("state")["config"]
        self.post("settings", {**config, "journal": True})
        self.post("chat", {"text": "Recuerda que trabajo en Bogotá"})
        self.post("organize", {"text": "Tarea: leer un libro"})
        state = mark.Mark(self.home).state()
        self.assertIn("Bogotá", state["notes"][0]["text"])
        self.assertFalse(state["tasks"][0]["done"])
        self.assertTrue(list((Path(config["vault"]) / "Kowalski/Diario").glob("*.md")))

    def test_direct_commands_never_require_model(self):
        with patch("mark.brain._catalog", side_effect=AssertionError):
            self.assertEqual(self.post("chat", {"text": "¿Cuánto es 9 por 7?"})["reply"], "63")
            r = self.post("chat", {"text": "Pon un temporizador de 25 minutos"})
            self.assertTrue(r["reply"])
            self.assertTrue(self.post("state")["timers"])

    def test_image_and_model_output_never_trigger_commands(self):
        with patch("mark.brain.answer", return_value={"reply": "Abre Steam"}) as model:
            result = self.post("chat", {"text": "Abre Google", "image": "/9j/"})
            self.assertNotIn("confirm", result)
            model.assert_called_once()
        self.post("chat", {"text": "Imagen", "image": "inválida"}, 400)
        self.post("pull", {"model": "externo"}, 400)
        self.post("install-voice", {}, 400)
