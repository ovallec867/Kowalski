"""Integración local del catálogo y los dos protocolos de conversación."""

from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import brain
from registry import Registry
from test_brain import simulate


class Provider(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.serve(None)

    def do_POST(self):
        self.serve(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))

    def serve(self, body):
        self.server.calls.append((self.path, self.headers.get("Authorization"), body))
        if self.path.startswith("/api/"):
            status, data = simulate(self.path, body)
        elif self.path == "/v1/chat/completions":
            status = 200
            data = {"choices": [{"message": {"content": "Aporte de " + body["model"]}}]}
        else:
            status, data = 401, {"error": "sin autorización"}
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


class TestRegistry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
        thread = threading.Thread(target=cls.http.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        cls.url = f"http://127.0.0.1:{cls.http.server_port}/v1"
        cls.addClassCleanup(cls.http.server_close)
        cls.addClassCleanup(cls.http.shutdown)

    def setUp(self):
        self.http.calls = []
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.catalog = Registry(self.home)
        port = patch.object(brain, "PORT", self.http.server_port)
        port.start()
        self.addCleanup(port.stop)
        self.api = dict(name="Remoto", model="chat-1", provider="openai", endpoint=self.url,
                        temperature=0.7, max_tokens=175, context=8192)
        self.custom = dict(name="María-2", role="Redactora", description="Crea cuentos infantiles.")

    def chats(self):
        return [(path, key, body) for path, key, body in self.http.calls
                if path.endswith("/chat") or path.endswith("/completions")]

    def test_defaults_and_stable_discovery(self):
        state = self.catalog.snapshot()
        self.assertEqual(len(state["agents"]), 6)
        self.assertEqual([m["model"] for m in state["models"]],
                         [brain.MEDIUM, brain.VISION, "deepseek-r1:1.5b"])
        self.assertEqual(state, Registry(self.home).snapshot())
        self.assertEqual(self.catalog.answer("Hola", [], "", "deepseek-r1:1.5b")["model"],
                         "deepseek-r1:1.5b")
        team = self.catalog.answer("@equipo dime algo", [], "")
        self.assertEqual(team["agents"], ["Mark", "Ada", "Vega", "Luna", "Bruno"])
        self.assertEqual(len(self.chats()), 6)

    def test_agent_specific_models_and_prefs(self):
        state = self.catalog.save_model(dict(self.api, token="example", revision=0))
        key = state["models"][0]["id"]
        state = self.catalog.save_agent(dict(self.custom, revision=1, model=key))
        edited = self.catalog.save_agent(dict(id="mark", revision=2, name="Pablo"))
        self.assertEqual(edited, Registry(self.home).snapshot())
        self.assertEqual(self.catalog.agent_names()[-1], "María-2")
        result = Registry(self.home).answer("@maria-2 cuéntame algo", [],
                                            "@María-2: Usa cuentos\n@Ada: Otro contexto\nEn Cali")
        self.assertEqual(result["agents"], ["Pablo", "María-2"])
        self.assertEqual(result["reply"], "Mensaje de Pablo")
        first, second = self.chats()
        self.assertEqual(first[:2], ("/v1/chat/completions", "Bearer example"))
        self.assertEqual(second[:2], ("/api/chat", None))
        self.assertEqual(first[2]["temperature"], .7)
        self.assertEqual(first[2]["max_tokens"], 175)
        self.assertEqual(first[2]["model"], "chat-1")
        self.assertIn(self.custom["description"], first[2]["messages"][0]["content"])
        prompt = first[2]["messages"][-1]["content"]
        self.assertIn("Usa cuentos", prompt)
        self.assertIn("En Cali", prompt)
        self.assertNotIn("Otro contexto", prompt)
        self.assertIn("Aporte de chat-1", second[2]["messages"][-1]["content"])
        self.assertEqual(state["agents"][-1]["model"], key)

    def test_vision_assignment_and_image_scope(self):
        key = self.catalog.save_model(dict(self.api, revision=0, vision=True))["models"][0]["id"]
        self.catalog.save_agent(dict(id="iris", revision=1, model=key))
        result = self.catalog.answer("¿Qué ves?", [], "", brain.MEDIUM, "/9j/")
        self.assertEqual(result["agents"], ["Mark", "Iris"])
        first, second = self.chats()
        parts = first[2]["messages"][-1]["content"]
        self.assertEqual(parts[1]["image_url"]["url"], "data:image/jpeg;base64,/9j/")
        self.assertNotIn("/9j/", str(second))
        self.catalog.save_model(dict(id=key, vision=False, revision=2))
        self.assertIn("visión", self.catalog.answer("¿Qué ves?", [], "", image="/9j/")["reply"])
        self.assertEqual(len(self.chats()), 2)

    def test_imported_api_is_opt_in(self):
        saved = self.catalog.save_model(dict(self.api, imported=True, revision=0))
        key = saved["models"][0]["id"]
        with patch("brain._catalog", return_value=[]):
            self.assertEqual(self.catalog.answer("Hola", [], "")["model"], "")
        self.assertFalse(self.chats())
        self.catalog.save_agent(dict(id="mark", revision=1, model=key))
        with patch("brain._catalog", side_effect=AssertionError):
            result = self.catalog.answer("Hola", [], "", brain.MEDIUM)
            self.assertEqual(result["reply"], "Aporte de chat-1")
            self.assertEqual(result["model"], "chat-1")
        self.catalog.save_model(dict(id=key, active=False, revision=2))
        self.assertIn("desactivado", self.catalog.answer("Hola", [], "")["reply"])
        self.assertEqual(len(self.chats()), 1)

    def test_ollama_settings_reach_backend(self):
        profile = self.catalog.snapshot()["models"][0]
        key = profile["id"]
        self.catalog.save_model(dict(profile, name="Texto", temperature=.82, context=16384,
                                     max_tokens=322, revision=0))
        result = self.catalog.answer("Hola", [], "")
        self.assertEqual(result["model"], brain.MEDIUM)
        self.assertEqual(self.chats()[0][2]["options"], {
            "temperature": .82, "num_ctx": 16384, "num_predict": 322})
        self.catalog.save_model(dict(id=key, active=False, revision=1))
        self.assertEqual(self.catalog.answer("Hola", [], "")["model"], brain.VISION)
        self.assertIn("desactivado", self.catalog.answer("Hola", [], "", key)["reply"])

    def test_token_lifecycle(self):
        created = self.catalog.save_model(dict(self.api, revision=0, token="example-key"))
        self.assertNotIn("example-key", json.dumps(created))
        self.assertNotIn("example-key", json.dumps(self.catalog.snapshot()))
        if os.name != "nt":
            self.assertEqual((self.home / "catalog.json").stat().st_mode & 0o777, 0o600)
        model = created["models"][0]
        self.assertTrue(model["has_token"])
        key = model["id"]
        edited = self.catalog.save_model(dict(model, revision=1, name="Editado"))
        self.assertTrue(edited["models"][0]["has_token"])
        cleared = self.catalog.save_model(dict(id=key, revision=2, clear_token=True))
        self.assertFalse(cleared["models"][0]["has_token"])
        self.catalog.save_model(dict(id=key, revision=3, token="new-key"))
        changed = self.catalog.save_model(dict(id=key, revision=4, endpoint=self.url + "/other/v1"))
        self.assertFalse(changed["models"][0]["has_token"])
        self.assertIn("401", self.catalog.answer("Hola", [], "", key)["reply"])
        self.assertIsNone(self.chats()[0][1])

    def test_malformed_or_unsafe_input(self):
        invalid = [
            {"context": 511}, {"max_tokens": 0}, {"max_tokens": 8193},
            {"temperature": float("nan")}, {"active": 1}, {"vision": "false"},
            {"provider": "custom"}, {"endpoint": "http://example.org/v1"},
            {"endpoint": "https://a:b@example.org/v1"}, {"model": "/etc/passwd"},
            {"model": "file:///weights"}, {"model": "../foo"}, {"token": "a\nb"},
            {"imported": True, "token": "key"}, {"imported": True, "extra": "field"},
            {"imported": True, "id": "x"}, {"imported": True, "api_key": "secret"},
        ]
        for fields in invalid:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.catalog.save_model({**self.api, "revision": 0, **fields})
        for fields in ({"name": "Áda"}, {"name": "equipo"}, {"name": "dos palabras"},
                       {"name": "1"}, {"description": ""}, {"model": "no existe"}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.catalog.save_agent({**self.custom, "revision": 0, **fields})
        self.assertEqual(self.catalog.snapshot()["revision"], 0)

    def test_concurrent_updates(self):
        barrier = threading.Barrier(2, timeout=3)
        def writer(n):
            try:
                Registry(self.home).save_agent(dict(self.custom, name="Agente" + str(n), revision=0))
                return True
            except ValueError:
                return False
        with patch("brain.models", side_effect=lambda: (barrier.wait(), [])[1]):
            with ThreadPoolExecutor(2) as pool:
                self.assertEqual(sorted(pool.map(writer, [1, 2])), [False, True])
        self.assertEqual(self.catalog.snapshot()["revision"], 1)
        with self.assertRaises(ValueError):
            self.catalog.save_agent(dict(self.custom, revision=0))


if __name__ == "__main__":
    unittest.main()
