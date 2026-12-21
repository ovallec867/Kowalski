"""Flujo de la isla por la API de Mark, sin abrir ventanas ni contactar a terceros."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import mark


class IslandChatTests(unittest.TestCase):
    song = "Mark, coloca YouTube, reproduce Vicente Fernández El Rey, la canción."
    query = "https://www.youtube.com/results?search_query=Vicente+Fern%C3%A1ndez+El+Rey"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.server = mark.create_server(Path(tmp.name), 0)
        self.addCleanup(self.server.server_close)
        worker = threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(self.server.shutdown)
        self.app = self.server.mark
        self.https = self.mock(http.client, "HTTPSConnection")
        self.execute = self.mock(mark.actions, "execute")
        self.model = self.mock(self.app.catalog, "answer")
        self.model.side_effect = AssertionError("Se consultó un modelo para una orden local")
        self.start = self.mock(self.server.player, "start")

    def mock(self, obj, attr):
        mock = patch.object(obj, attr)
        self.addCleanup(mock.stop)
        return mock.start()

    def post(self, route, payload, expected=200, **headers):
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=3)
        try:
            conn.request("POST", "/api/" + route, json.dumps(payload),
                         {"Origin": "http://" + self.server.host, "X-Mark": self.server.token,
                          "Content-Type": "application/json", **headers})
            with conn.getresponse() as response:
                result = json.load(response)
                self.assertEqual(response.status, expected, result)
                return result
        finally:
            conn.close()

    def proposal(self, phrase):
        return self.post("chat", {"text": phrase})

    def approve(self, proposal, expected=200, **overrides):
        return self.post("decide", {"id": proposal["confirm"], "approve": True, "playback": "island",
                                    **overrides}, expected)

    def test_song_uses_approved_query_only_once(self):
        proposal = self.proposal(self.song)
        self.assertTrue(proposal["mediaChoice"])
        self.assertNotIn("media", proposal)
        self.https.assert_not_called()
        self.start.assert_not_called()
        response = self.https.return_value.getresponse.return_value.__enter__.return_value
        response.status = 200
        response.read.return_value = b'"videoRenderer":{"videoId":"Abc123_-456"}'
        media = self.approve(proposal, target="https://example.org", videoId="abcdefghijk")["media"]
        self.assertEqual(media["title"], "Vicente Fernández El Rey")
        self.assertEqual(media["videoId"], "Abc123_-456")
        self.assertEqual(media["url"], "https://www.youtube.com/watch?v=Abc123_-456")
        self.assertEqual(media["player"], self.server.player.origin)
        self.assertNotEqual(media["player"], "http://" + self.server.host)
        self.approve(proposal, 400)
        self.start.assert_called_once_with()
        self.https.assert_called_once()
        self.execute.assert_not_called()

    def test_cancel_and_expiration_do_not_contact_youtube(self):
        for answer in (False, 1, "true"):
            pending = self.proposal(self.song)
            self.assertNotIn("media", self.approve(pending, approve=answer))
            self.approve(pending, 400)
        pending = self.proposal(self.song)
        with patch("mark.time.monotonic", return_value=1e15):
            self.approve(pending, 400)
        self.start.assert_not_called()
        self.https.assert_not_called()
        self.execute.assert_not_called()

    def test_only_video_proposals_can_use_the_island(self):
        for text in ("Abre YouTube", "Busca rancheras en YouTube", "Abre Steam"):
            with self.subTest(text=text):
                pending = self.proposal(text)
                self.assertNotIn("mediaChoice", pending)
                self.approve(pending, 400)
        self.start.assert_not_called()
        self.https.assert_not_called()
        self.execute.assert_not_called()

    def test_desktop_microphone_only_accepts_music(self):
        for phrase in ("Recuerda que esto es privado", "Tarea ir al banco", "Abre Steam",
                       "Crea el archivo musica.txt con hola", "Haz un resumen", "Busca jazz en YouTube"):
            with self.subTest(phrase=phrase):
                self.post("chat", {"text": phrase, "musicOnly": True}, 400)
        self.assertFalse(self.app.pending)
        self.assertFalse(self.app.state()["notes"])
        self.assertFalse(self.app.state()["tasks"])
        control = self.post("chat", {"text": "Mark, pausa la canción", "musicOnly": True})
        self.assertEqual(control["playbackControl"], "pause")
        song = self.post("chat", {"text": self.song, "musicOnly": True})
        self.assertTrue(song["mediaChoice"])
        self.assertEqual(song["operation"], "youtube")
        self.https.assert_not_called()
        self.model.assert_not_called()
        self.execute.assert_not_called()

    def test_missing_video_leaves_a_search_link(self):
        self.https.return_value.request.side_effect = TimeoutError
        media = self.approve(self.proposal(self.song))["media"]
        self.assertEqual(media["videoId"], "")
        self.assertEqual(media["url"], self.query)
        self.assertNotIn("player", media)
        self.start.assert_not_called()
        self.execute.assert_not_called()

    def test_link_works_without_a_search(self):
        pending = self.proposal("Mark, pon https://youtu.be/Abc123_-456?t=1m20s&si=privado")
        self.assertTrue(pending["mediaChoice"])
        media = self.approve(pending)["media"]
        self.assertEqual(media["start"], 80)
        self.assertNotIn("privado", media["url"])
        self.https.assert_not_called()
        self.start.assert_called_once_with()

    def test_controls_are_local_and_unambiguous(self):
        for phrase, action in (("Mark, pausa la música", "pause"), ("Reanuda la canción", "play"),
                               ("Adelanta diez segundos", "forward"), ("Retrocede 10 segundos", "back"),
                               ("Sube el volumen", "up"), ("Baja el volumen, por favor", "down"),
                               ("Muestra la isla dinámica", "show"), ("Oculta la isla", "hide"),
                               ("Detén la música", "stop")):
            with self.subTest(phrase=phrase):
                self.assertEqual(self.proposal(phrase)["playbackControl"], action)
        self.model.side_effect = None
        self.model.return_value = {"reply": "Pausa la música"}
        for phrase in ("Continúa", "No pauses la música", "¿Cómo subo el volumen?"):
            self.assertNotIn("playbackControl", self.proposal(phrase))
        self.assertEqual(self.model.call_count, 3)
        self.assertFalse(self.app.pending)
        self.start.assert_not_called()
        self.https.assert_not_called()

    def test_isolated_player_cannot_request_a_desktop_window(self):
        bridge = self.mock(self.app.island, "request")
        self.post("island", {"op": "open"}, 403, Origin=self.server.player.origin)
        self.post("island", {"op": "open"}, 403, **{"X-Mark": ""})
        bridge.assert_not_called()


if __name__ == "__main__":
    unittest.main()
