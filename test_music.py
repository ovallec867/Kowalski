"""Órdenes musicales y resolución para la isla, sin abrir el navegador ni acceder a la red."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import quote_plus

import actions


class MusicTests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.folder = Path(home.name)
        self.video = "aqz-KE_bPkQ"
        self.watch = "https://www.youtube.com/watch?v=" + self.video
        self.search = "https://www.youtube.com/results?search_query="
        https = patch("actions.http.client.HTTPSConnection")
        self.https = https.start()
        self.addCleanup(https.stop)
        launch = patch("actions._open_target", side_effect=AssertionError("Apertura duplicada"))
        launch.start()
        self.addCleanup(launch.stop)

    def plan(self, text):
        return actions.plan(text, self.folder)

    def test_spoken_titles(self):
        for text, title in [
            ("Mark, coloca YouTube, reproduce Vicente Fernández El Rey, la canción.", "Vicente Fernández El Rey"),
            ("coloca you tube reproduce vicente fernandez el rey la cancion", "vicente fernandez el rey"),
            ("Pon en YouTube la canción El Rey de Vicente Fernández", "El Rey de Vicente Fernández"),
            ("Abre YouTube y pon El Rey", "El Rey"),
            ("Pon la canción El Rey", "El Rey"),
            ("Colócame la canción El Rey, por favor", "El Rey"),
            ("Pon música de Vicente Fernández", "música de Vicente Fernández"),
            ("Reproduce AC/DC", "AC/DC"),
            ("Reproduce jazz & blues #1", "jazz & blues #1"),
        ]:
            with self.subTest(text=text):
                proposal = self.plan(text)
                self.assertTrue(actions.is_youtube_media(proposal))
                self.assertEqual(proposal["action"], "youtube")
                self.assertEqual(proposal["target"], self.search + quote_plus(title))
                self.assertIn(title, proposal["summary"])
        self.https.assert_not_called()

    def test_links_preserve_only_video_and_offset(self):
        proposal = self.plan(f"Coloca https://youtu.be/{self.video}?si=privado&t=2m3s")
        self.assertTrue(actions.is_youtube_media(proposal))
        self.assertEqual(actions.youtube_media(proposal), {
            "videoId": self.video, "title": "Vídeo de YouTube", "start": 123, "url": self.watch + "&t=123s"})
        self.https.assert_not_called()

    def test_resolve_once_and_only_after_planning(self):
        proposal = self.plan("Reproduce café & jazz #1")
        self.https.assert_not_called()
        connection = self.https.return_value
        response = connection.getresponse.return_value.__enter__.return_value
        response.status = 200
        response.read.return_value = b'"videoRenderer":{"videoId":"aqz-KE_bPkQ"}'
        self.assertEqual(actions.youtube_media(proposal), {
            "videoId": self.video, "title": "café & jazz #1", "start": 0, "url": self.watch})
        self.https.assert_called_once_with("www.youtube.com", timeout=5)
        self.assertEqual(connection.request.call_args.args, ("GET", "/results?search_query=caf%C3%A9+%26+jazz+%231"))
        response.read.assert_called_once_with(2 * 1024 * 1024)
        connection.close.assert_called_once()

    def test_timeout_returns_search_without_opening_it(self):
        self.https.return_value.request.side_effect = TimeoutError
        media = actions.youtube_media(self.plan("Coloca YouTube y reproduce El Rey"))
        self.assertEqual(media, {"videoId": "", "title": "El Rey", "start": 0, "url": self.search + "El+Rey"})
        self.https.return_value.close.assert_called_once()

    def test_site_and_search_only_are_not_playback(self):
        for text in ("Coloca YouTube", "Abre YouTube", "Busca jazz en YouTube",
                     "Abre YouTube y busca jazz", "Coloca YouTube, busca jazz", "Abre Steam",
                     "Pon música de jazz en Google"):
            with self.subTest(text=text):
                proposal = self.plan(text)
                self.assertIsNotNone(proposal)
                self.assertFalse(actions.is_youtube_media(proposal))
                self.assertIsNone(actions.youtube_media(proposal))
        self.https.assert_not_called()

    def test_no_implicit_search_for_other_instructions_or_files(self):
        for text in ("reproduce de nuevo", "reproduce la canción", "reproduce mi grabación",
                     "reproduce el error de ayer", "reproduce jazz en Spotify", "reproduce este archivo",
                     "reproduce https://example.org/clip", "reproduce vídeo.mp4", "reproduce ../carta.txt",
                     "reproduce mis.datos@example.org", "reproduce El Rey y abre Gmail",
                     "reproduce la nota de hoy", "reproduce mis mensajes", "no reproduzcas el vídeo"):
            with self.subTest(text=text):
                self.assertIsNone(self.plan(text))
        self.https.assert_not_called()

    def test_tampering_is_rejected_before_search(self):
        proposal = self.plan("Reproduce El Rey")
        for changes in ({"target": self.search + "Otra"}, {"command": "Abre YouTube"},
                        {"target": "https://example.org"}, {"videoId": "abcdefghijk"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                actions.youtube_media({**proposal, **changes})
        direct = self.plan(self.watch)
        with self.assertRaises(ValueError):
            actions.youtube_media({**direct, "target": self.watch + "&t=9s"})
        self.https.assert_not_called()


if __name__ == "__main__":
    unittest.main()
