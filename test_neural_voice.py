import base64
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_speech import sample
from voice import Speech


class NeuralVoiceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.speech = Speech(self.home)

    def test_defaults_and_migration(self):
        legacy = dict(provider="simple", url="https://example.org/speak", enabled=True)
        (self.home / "speech.json").write_text(json.dumps(legacy))
        speech = Speech(self.home)
        self.assertEqual(speech.snapshot()["profile"], "system")
        self.assertFalse(speech.snapshot()["installed"])
        view = speech.save(dict(native="es-CO · Español", style="calm"))
        self.assertEqual(Speech(self.home).snapshot(), view)
        self.assertTrue(view["enabled"])
        self.assertEqual(view["url"], legacy["url"])

    def test_uninstalled_unknown_and_bad_input(self):
        with patch("subprocess.run") as run:
            for change in (dict(profile="claude"), dict(profile="../voz"), dict(style="otro"),
                           dict(native="x\n"), dict(native="x" * 301), dict(profile=[])):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    self.speech.save(change)
            for profile in ("daniela", "../voz"):
                with self.assertRaises(ValueError):
                    self.speech.synthesize("Hola", profile)
            run.assert_not_called()

    def test_local_preview_never_sends_to_remote_api(self):
        self.speech.save(dict(enabled=True, url="https://example.org/voice", token="ejemplo"))
        with patch("safe_http.post_audio") as remote, patch.object(self.speech.neural, "ready", return_value=True), \
                patch("neural_voice._generate", return_value=sample()) as run:
            for profile in ("claude", "daniela"):
                result = self.speech.synthesize("Prueba", profile)
                self.assertEqual(base64.b64decode(result["audio"]), sample())
                self.assertEqual(result["mime"], "audio/wav")
                run.assert_called_with(self.speech.neural.root, profile, "Prueba")
            self.assertEqual(self.speech.snapshot()["profile"], "system")
            with self.assertRaises(ValueError):
                self.speech.synthesize("Hola", "desconocida")
            self.speech.save(dict(profile="daniela", enabled=False))
            self.speech.synthesize("Hola")
            run.assert_called_with(self.speech.neural.root, "daniela", "Hola")
            remote.assert_not_called()

    def test_corrupt_download_and_failed_install_leave_no_files(self):
        with patch("neural_voice.urllib.request.urlopen", side_effect=[io.BytesIO(b"changed"), OSError()]), \
                patch("subprocess.run") as run:
            for _ in range(2):
                with self.assertRaises(RuntimeError):
                    self.speech.install()
                self.assertEqual(list(self.home.iterdir()), [])
            run.assert_not_called()

    def test_timeout_length_concurrency_and_process_privacy(self):
        with patch.object(self.speech.neural, "ready", return_value=True), patch("subprocess.run") as run:
            with self.assertRaises(ValueError):
                self.speech.synthesize("x" * 301, "claude")
            with self.speech.neural._worker:
                with self.assertRaises(ValueError):
                    self.speech.synthesize("Hola", "claude")
                with self.assertRaises(ValueError):
                    self.speech.install()
            run.assert_not_called()
            run.side_effect = [subprocess.TimeoutExpired("tts", 60),
                               subprocess.CompletedProcess([], 0, stdout=sample())]
            with self.assertRaises(RuntimeError):
                self.speech.synthesize("Hola", "claude")
            self.speech.synthesize("Prueba privada", "claude")
            self.assertNotIn("Prueba privada", str(run.call_args.args))
            self.assertEqual(run.call_args.kwargs["input"], b"Prueba privada")
            self.assertIn("-I", run.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
