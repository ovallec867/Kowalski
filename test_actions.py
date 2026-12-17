"""Pruebas locales. Ninguna abre ventanas, mueve el ratón real ni necesita Internet."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import actions


class ActionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()

    def prepare(self, text):
        return actions.plan(text, self.folder)

    def do(self, text):
        proposal = self.prepare(text)
        self.assertIsNotNone(proposal)
        return actions.execute(json.loads(json.dumps(proposal)), self.folder)

    def test_sites_and_escaped_search(self):
        with patch("actions._open_target") as open_target:
            proposal = self.prepare("Mark, por favor abre YouTube.")
            open_target.assert_not_called()
            actions.execute(proposal, self.folder)
            open_target.assert_called_once_with("https://www.youtube.com/")
            self.do("Abre YouTube y busca jazz")
            open_target.assert_called_with("https://www.youtube.com/results?search_query=jazz")
            self.do("Busca en Google café & té #1")
            open_target.assert_called_with("https://www.google.com/search?q=caf%C3%A9+%26+t%C3%A9+%231")
            self.do("Busca jazz en YouTube")
            open_target.assert_called_with("https://www.youtube.com/results?search_query=jazz")
            self.do("Abre mi carpeta")
            open_target.assert_called_with(str(self.folder))

    def test_reject_unsupported_targets_and_changed_proposal(self):
        for text in ("Abre https://example.com", "Abre la terminal", "Abre Steam && algo",
                     "Abre file:///tmp/abc", "Borra todo", "Crea un vídeo sobre animales"):
            self.assertIsNone(self.prepare(text))
        proposal = self.prepare("Abre Google")
        proposal["target"] = "file:///tmp/abc"
        with patch("actions._open_target") as open_target, self.assertRaises(ValueError):
            actions.execute(proposal, self.folder)
        open_target.assert_not_called()

    def test_apps_and_file_launch(self):
        with patch("actions._app") as app:
            for command, name in [("Steam", "steam"), ("Obsidian", "obsidian"),
                                  ("Visual Studio Code", "vs code"), ("el editor de texto", "editor")]:
                self.do("Abre " + command)
                app.assert_called_with(name, None)
            self.do("Crea mi lista.md con Aprender")
            self.do("Abre mi lista.md en VS Code")
            app.assert_called_with("vs code", self.folder / "mi lista.md")

    def test_pointer_no_clicks(self):
        with patch("actions._move") as move:
            self.prepare("Mueve el cursor a 320 240")
            move.assert_not_called()
            for text in ("mueve el cursor a 320 240", "Mueve el ratón a 320, 240"):
                self.do(text)
                move.assert_called_with(320, 240)
            self.assertIsNone(self.prepare("Mueve el ratón a -1 0"))
            self.assertIsNone(self.prepare("Mueve el cursor a 320 240 y haz clic"))
            with self.assertRaises(ValueError):
                self.prepare("Mueve el ratón a 99999 0")
            self.assertEqual(move.call_count, 2)

    def test_x11_checks_display_bounds_and_closes_connection(self):
        x11 = Mock()
        x11.XOpenDisplay.return_value = 10
        x11.XDefaultRootWindow.return_value = 33
        x11.XDisplayWidth.return_value = 320
        x11.XDisplayHeight.return_value = 240
        with patch.dict(os.environ, {}, clear=True), patch("actions.ctypes.CDLL", return_value=x11):
            for x, y in [(0, 240), (320, 0)]:
                with self.assertRaises(ValueError):
                    actions._move_x11(x, y)
            x11.XWarpPointer.assert_not_called()
            actions._move_x11(319, 239)
            x11.XWarpPointer.assert_called_once_with(10, 0, 33, 0, 0, 0, 0, 319, 239)
            self.assertEqual(x11.XCloseDisplay.call_count, 3)

    def test_windows_pointer_api(self):
        desktop = Mock()
        desktop.user32.GetSystemMetrics.side_effect = [1280, 720, 1280, 720]
        with patch.object(actions.sys, "platform", "win32"), patch.object(
            actions.ctypes, "windll", desktop, create=True
        ):
            actions._move(1279, 719)
            with self.assertRaises(ValueError):
                actions._move(1280, 719)
            desktop.user32.SetCursorPos.assert_called_once_with(1279, 719)

    def test_macos_pointer_api(self):
        cg = Mock()
        cg.CGDisplayBounds.return_value = Mock(width=1440, height=900)
        cg.CGWarpMouseCursorPosition.return_value = 0
        with patch("actions.ctypes.CDLL", return_value=cg):
            actions._move_mac(300, 450)
            with self.assertRaises(ValueError):
                actions._move_mac(500, 900)
            cg.CGWarpMouseCursorPosition.assert_called_once()
            point = cg.CGWarpMouseCursorPosition.call_args.args[0]
            self.assertEqual((point.x, point.y), (300, 450))

    def test_create_read_edit_backup(self):
        path = self.folder / "ideas.txt"
        proposal = self.prepare("Crea el archivo ideas.txt con Hola")
        self.assertFalse(path.exists())
        actions.execute(proposal, self.folder)
        with self.assertRaises(ValueError):
            actions.execute(proposal, self.folder)
        self.do("Añade a ideas.txt: Más ideas")
        self.assertEqual(self.do("Lee ideas.txt"), "Hola\nMás ideas\n")
        self.do("Reemplaza en ideas.txt: Hola por Adiós")
        self.assertEqual(path.read_bytes(), "Adiós\nMás ideas\n".encode())
        self.assertIn("ideas.txt", self.do("Lista mis archivos"))
        copies = {p.read_bytes() for p in self.folder.glob("*.bak")}
        self.assertEqual(copies, {b"Hola", "Hola\nMás ideas\n".encode()})
        with self.assertRaises(ValueError):
            self.do("Reemplaza en ideas.txt: Ausente por Otra cosa")
        self.assertEqual(path.read_bytes(), "Adiós\nMás ideas\n".encode())

    def test_edit_checks_existing_file_and_size(self):
        path = self.folder / "lista.md"
        path.write_bytes(b"Tarea 1\r\n")
        proposal = self.prepare("Añade a lista.md: Tarea 2")
        path.write_bytes(b"Tarea actualizada\r\n")
        with self.assertRaises(ValueError):
            actions.execute(proposal, self.folder)
        self.assertEqual(path.read_bytes(), b"Tarea actualizada\r\n")
        self.do("Añade a lista.md: Tarea 2")
        self.assertEqual(path.read_bytes(), b"Tarea actualizada\r\nTarea 2\r\n")
        path.write_bytes(b"a" * 16384)
        with self.assertRaises(ValueError):
            self.do("Añade a lista.md: texto demasiado largo")
        self.assertEqual(path.read_bytes(), b"a" * 16384)

    def test_file_limits(self):
        for unsafe in ("../abc.txt", "/abc.txt", "x.py", "x.cmd", "CON.txt", ".env",
                       "x.html", r"C:\abc.txt", "x.txt:stream", "-a.txt"):
            with self.subTest(unsafe=unsafe):
                try:
                    proposal = self.prepare("Crea el archivo " + unsafe + " con prueba")
                except ValueError:
                    continue
                self.assertIsNone(proposal)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_link_protection(self):
        original = self.folder / "original.txt"
        link = self.folder / "enlace.txt"
        original.write_bytes(b"original")
        try:
            link.symlink_to(original)
        except OSError as exc:
            self.skipTest(str(exc))
        for command in ("Lee enlace.txt", "Añade a enlace.txt: cambio", "Calcula el hash de enlace.txt"):
            with self.assertRaises(ValueError):
                self.prepare(command)
        self.assertNotIn("enlace.txt", self.do("Lista mis archivos"))

    def test_sha256(self):
        path = self.folder / "paquete.zip"
        path.write_bytes(b"datos")
        digest = hashlib.sha256(b"datos").hexdigest()
        self.assertIn(digest, self.do("Calcula el hash de paquete.zip"))
        self.assertIn(" coincide ", self.do("Verifica paquete.zip con SHA-256 " + digest.upper()))
        self.assertIn("NO coincide", self.do("Verifica paquete.zip con SHA-256 " + "0" * 64))

    def test_video_reject_invalid_requests(self):
        (self.folder / "clip.mp4").touch()
        with self.assertRaises(ValueError):
            self.prepare("Recorta clip.mp4 de 2 a 1 segundos")
        with self.assertRaises(ValueError):
            self.prepare("Recorta clip.mp4 de 1 a 400 segundos")
        with patch("actions.shutil.which", return_value=None), self.assertRaisesRegex(RuntimeError, "FFmpeg"):
            self.do("Recorta clip.mp4 de 1 a 2 segundos")
        self.assertFalse((self.folder / "clip-1-2.mp4").exists())

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Requiere FFmpeg y ffprobe")
    def test_video_real(self):
        source = self.folder / "foto.png"
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i",
                        "color=red:s=320x240", "-frames:v", "1", "-threads", "1", str(source)],
                       check=True, timeout=15)
        data = source.read_bytes()
        self.do("Crea un video con foto.png de 3 segundos")
        self.do("Recorta foto-0-3.mp4 de 1 a 2 segundos")
        self.assertEqual(source.read_bytes(), data)
        for filename, duration in [("foto-0-3.mp4", 3), ("foto-0-3-1-2.mp4", 1)]:
            result = subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,duration",
                 "-of", "json", str(self.folder / filename)], timeout=10)
            stream = json.loads(result)["streams"][0]
            self.assertEqual(stream["codec_name"], "h264")
            self.assertAlmostEqual(float(stream["duration"]), duration, places=1)
        with self.assertRaises(ValueError):
            self.do("Crea un video con foto.png de 3 segundos")


if __name__ == "__main__":
    unittest.main()
