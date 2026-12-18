"""Regresiones de integración entre el chat, la bóveda y los proveedores configurables."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import mark
import safe_http


class ApplicationFlow(unittest.TestCase):
    def setUp(self):
        profile = tempfile.TemporaryDirectory()
        self.addCleanup(profile.cleanup)
        self.home = Path(profile.name)
        self.app = mark.Mark(self.home)
        self.file = self.app.memory.root / "Tareas.md"

    def chat(self, text):
        return self.app.dispatch("/api/chat", {"text": text})

    def test_two_step_delete_for_chat_and_stale_changes(self):
        self.chat("Tarea: Café")
        key = self.chat("Elimina la tarea café")["confirm"]
        self.assertEqual(len(self.app.state()["tasks"]), 1)
        self.file.write_text(self.file.read_text("utf8").replace("Café", "Reunión"), "utf8")
        with self.assertRaisesRegex(ValueError, "cambió"):
            self.app.decide({"id": key, "approve": True})
        self.app.decide({"id": self.chat("Borra tarea reunión")["confirm"], "approve": False})
        self.assertEqual(len(self.app.state()["tasks"]), 1)
        key = self.chat("Elimina tarea reunión")["confirm"]
        self.app.decide({"id": key, "approve": True})
        self.assertFalse(self.app.state()["tasks"])

    @patch("brain.models", return_value=[])
    def test_renamed_lead_still_accepts_commands(self, _):
        self.app.dispatch("/api/catalog/agent", {"id": "mark", "name": "Mía", "revision": 0})
        self.app = mark.Mark(self.home)
        self.chat("Mía, tarea: revisar el libro")
        self.chat("Mark, inicia tarea revisar el libro")
        self.assertEqual(self.app.state()["tasks"][0]["status"], "En progreso")
        self.assertIn("@Mía:", self.chat("Enseña a Mía: usa ejemplos")["reply"])

    def test_watch_external_and_damaged_files(self):
        self.chat("Tarea: escribir")
        state = self.app.state()
        request = {"stamp": state["task_stamp"], "vault": state["config"]["vault"]}
        self.assertTrue(self.app.dispatch("/api/tasks/watch", request)["unchanged"])
        saved = self.file.read_text("utf8")
        self.file.write_text(saved+saved, "utf8")
        state = self.app.dispatch("/api/tasks/watch", request)
        self.assertIn("repetido", state["tasks_error"])
        recovered = mark.Mark(self.home)
        self.assertIn("tasks_error", recovered.state())
        self.assertEqual(recovered.chat({"text": "2 + 2"})["reply"], "4")
        self.file.write_text(saved.replace("[ ]", "[x]"), "utf8")
        self.assertTrue(recovered.state()["tasks"][0]["done"])
        with self.assertRaisesRegex(ValueError, "bóveda"):
            recovered.dispatch("/api/tasks", {"vault": "/otra", "op": "create", "task": {"text": "abc"}})

    def test_query_lists_and_explicit_changes(self):
        self.chat("Tarea: Viajar para mañana a las 08:00")
        self.assertIn("Viajar", self.chat("Próximas tareas")["reply"])
        self.chat("Mueve tarea Viajar para hoy a las 9:05")
        self.chat("Pon prioridad de tarea Viajar a urgente")
        self.assertIn("Viajar", self.chat("Tareas de hoy")["reply"])
        self.assertEqual(self.app.state()["tasks"][0]["priority"], "Urgente")
        self.chat("Pausa tarea Viajar")
        self.assertEqual(self.app.state()["tasks"][0]["status"], "En espera")
        self.chat("Completa tarea Viajar")
        self.assertNotIn("Viajar", self.chat("Tareas de hoy")["reply"])
        self.assertIn("Viajar", self.chat("Tareas completadas")["reply"])

    def test_private_urls_and_headers(self):
        bad = ["https://192.168.1.4/v1", "https://[::ffff:127.0.0.1]/",
               "http://site.test/", "file:///tmp/mark", "https://api.example.com/?secret=test",
               "https://api.example.com:77777/v1", "https://user:password@example.com"]
        for value in bad:
            with self.subTest(value=value), self.assertRaises(ValueError):
                safe_http.validate_url(value)
        with self.assertRaises(ValueError):
            safe_http.post_json("http://127.0.0.1:1", {}, {"Host": "other"})
        with patch("socket.getaddrinfo", return_value=[(0, 0, 0, "", ("10.2.3.4", 443))]), \
                patch("socket.create_connection") as connect:
            with self.assertRaises(ValueError):
                safe_http.post_json("https://service.example.com/v1", {})
            connect.assert_not_called()

    def test_no_redirects_no_response_body_in_errors_and_bounded_wait(self):
        called = []

        class API(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                called.append(self.path)
                if self.path == "/slow":
                    time.sleep(.3)
                    return
                self.send_response(302 if self.path == "/move" else 200)
                self.send_header("Location", "/different")
                self.end_headers()
                self.wfile.write(json.dumps({"message": "sensitive data"}).encode())

        with ThreadingHTTPServer(("127.0.0.1", 0), API) as http:
            worker = threading.Thread(target=http.serve_forever, args=(.02,), daemon=True)
            worker.start()
            try:
                for path in ("/move", "/slow", "/big"):
                    with self.assertRaises(RuntimeError) as error:
                        safe_http.post_json(f"http://127.0.0.1:{http.server_port}{path}", {},
                                            timeout=.1, limit=16)
                    self.assertNotIn("sensitive", str(error.exception))
                self.assertEqual(called, ["/move", "/slow", "/big"])
            finally:
                http.shutdown()
                worker.join()
