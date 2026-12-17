import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import voice


class TestVoice(unittest.TestCase):
    def test_invalid_pcm_never_starts_decoder(self):
        with patch.object(voice, "_run") as run:
            for pcm in (b"", b"a", "voz", bytes(voice.MAX_BYTES + 2)):
                with self.subTest(size=len(pcm)), self.assertRaises(ValueError):
                    voice.transcribe(pcm)
            run.assert_not_called()

    def test_uninstalled(self):
        with patch.object(voice, "available", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "instalar"):
                voice.transcribe(b"ab")

    @patch.object(voice, "available", return_value=True)
    def test_audio_passes_via_stdin_and_transcript_is_utf8(self, _available):
        pcm = bytes(voice.MAX_BYTES)
        with patch("subprocess.run", return_value=Mock(stdout="acción".encode())) as run:
            self.assertEqual(voice.transcribe(pcm), "acción")
            self.assertIs(run.call_args.kwargs["input"], pcm)
            self.assertIn("-I", run.call_args.args[0])

    @patch.object(voice, "available", return_value=True)
    def test_recovers_after_timeout_and_silence(self, _available):
        effects = [subprocess.TimeoutExpired("voice.py", 60), "", "hola"]
        with patch.object(voice, "_run", side_effect=effects):
            with self.assertRaises(RuntimeError):
                voice.transcribe(b"ab")
            with self.assertRaises(ValueError):
                voice.transcribe(b"ab")
            self.assertEqual(voice.transcribe(b"ab"), "hola")

    def test_segments_after_pause(self):
        vosk = Mock()
        decoder = vosk.KaldiRecognizer.return_value
        decoder.AcceptWaveform.side_effect = [True, False, False]
        decoder.Result.return_value = '{"text":"mi tarea"}'
        decoder.FinalResult.return_value = '{"text":" llamar a Marta"}'
        with patch.dict("sys.modules", {"vosk": vosk}):
            self.assertEqual(voice._decode(bytes(18000)), "mi tarea llamar a Marta")
        vosk.Model.assert_called_once_with(model_path=str(voice.MODEL))
        vosk.KaldiRecognizer.assert_called_once_with(vosk.Model.return_value, 16000)

    def test_tampered_model_is_not_installed(self):
        with tempfile.TemporaryDirectory() as directory:
            home = pathlib.Path(directory)
            archive = home / "fake.zip"
            archive.write_bytes(b"incompleto")
            with patch.multiple(voice, HOME=home, MODEL=home / "model"), patch("builtins.print"):
                with self.assertRaisesRegex(ValueError, "ZIP"):
                    voice._install_model(archive)
                self.assertFalse(voice.MODEL.exists())


if __name__ == "__main__":
    unittest.main()
