import base64
import io
import json
import os
import tempfile
import threading
import unittest
import wave
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

from voice import Speech


def sample():
    data = io.BytesIO()
    with wave.open(data, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        wav.writeframes(bytes(3200))
    return data.getvalue()


class SpeechTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.speech = Speech(self.home)
        self.url = "https://example.org/voice"
        self.token = "ejemplo-de-prueba"
        self.config = dict(enabled=True, url=self.url, token=self.token)

    def test_opt_in_and_length(self):
        with patch("safe_http.post_audio") as request:
            self.assertFalse(self.speech.snapshot()["enabled"])
            with self.assertRaises(ValueError):
                self.speech.synthesize("Hola")
            self.speech.save(self.config)
            for text in ("", "  ", None, "a" * 1601):
                with self.assertRaises(ValueError):
                    self.speech.synthesize(text)
            request.assert_not_called()

    def test_stores_separate_key_without_returning_it(self):
        view = self.speech.save(self.config)
        self.assertTrue(view["has_key"])
        self.assertNotIn(self.token, json.dumps(view))
        self.assertNotIn(self.token, (self.home / "speech.json").read_text())
        key = self.home / "speech.key"
        if os.name == "posix":
            self.assertEqual(key.stat().st_mode & 0o777, 0o600)
        saved = Speech(self.home)
        self.assertEqual(saved.snapshot(), view)
        self.assertTrue(saved.save({"token": "", "model": "local"})["has_key"])
        self.assertFalse(saved.save({"clear_token": True})["has_key"])
        self.assertFalse(key.exists())

    def test_invalid_destination_and_header(self):
        for change in (dict(url=""), dict(url="http://example.org/speech"),
                       dict(url="https://test:pass@example.org/voice"),
                       dict(url=self.url + "?apikey=foo"), dict(url=self.url + "/" + self.token),
                       dict(url="https://192.168.1.1/speech"), dict(header="Host"),
                       dict(token="abc\r\nX-Header: fake"), dict(provider="other"),
                       dict(enabled="yes"), dict(provider="elevenlabs", voice="../other")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.speech.save(self.config | change)
        self.assertFalse(self.speech.snapshot()["enabled"])

    def test_destination_change_resets_key(self):
        for change in (dict(url=self.url + "/new"), dict(provider="simple"), dict(header="X-API-Key")):
            self.speech.save(self.config | dict(provider="openai", header="Authorization"))
            self.assertFalse(self.speech.save(change)["has_key"])
            self.assertFalse(Speech(self.home).snapshot()["has_key"])
        self.speech.save(self.config)
        path = self.home / "speech.json"
        path.write_text(path.read_text().replace("example.org", "example.net"))
        self.assertFalse(Speech(self.home).snapshot()["has_key"])

    def test_rejects_bad_responses_and_sanitizes_errors(self):
        self.speech.save(self.config)
        logs = io.StringIO()
        with patch("safe_http.post_audio") as request, redirect_stdout(logs), redirect_stderr(logs):
            request.side_effect = [RuntimeError(self.token), ("text/plain", b"no"),
                                   ("audio/mpeg", self.token.encode()), ("audio/mpeg", b""),
                                   ("audio/wav", bytes(6_000_001))]
            for _ in range(5):
                with self.assertRaises(RuntimeError) as failure:
                    self.speech.synthesize("Hola")
                self.assertNotIn(self.token, str(failure.exception))
        self.assertEqual(logs.getvalue(), "")

    def test_local_http_with_audio_and_provider_formats(self):
        observed = []
        audio = sample()

        class Listener(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                observed.append((self.path, payload, self.headers))
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.end_headers()
                self.wfile.write(audio)

        with HTTPServer(("127.0.0.1", 0), Listener) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                for provider, header, body in (
                        ("openai", "Authorization", dict(input="¡Hola!", model="tts-1", voice="alloy")),
                        ("simple", "X-API-Key", dict(text="¡Hola!")),
                        ("elevenlabs", "xi-api-key", dict(text="¡Hola!", model_id="tts-1"))):
                    url = f"http://127.0.0.1:{server.server_port}/speak"
                    self.speech.save(dict(url=url, provider=provider, token=self.token,
                                          enabled=True, header=header))
                    result = self.speech.synthesize("¡Hola!")
                    path, payload, headers = observed.pop()
                    self.assertEqual(path, "/speak/alloy" if provider == "elevenlabs" else "/speak")
                    self.assertEqual(payload, body)
                    self.assertEqual(headers[header], ("Bearer " if provider == "openai" else "") + self.token)
                    self.assertEqual(result["mime"], "audio/wav")
                    self.assertEqual(base64.b64decode(result["audio"]), audio)
            finally:
                server.shutdown()
                worker.join()


if __name__ == "__main__":
    unittest.main()
