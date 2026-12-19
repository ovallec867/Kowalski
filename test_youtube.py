"""Planes y confirmación de YouTube, sin tráfico externo ni ventanas."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import actions
from mark import Mark


class YouTubeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.base = "https://www.youtube.com/watch?v=aqz-KE_bPkQ"
        https = patch("actions.http.client.HTTPSConnection")
        launch = patch("actions._open_target")
        self.https = https.start()
        self.addCleanup(https.stop)
        self.launch = launch.start()
        self.addCleanup(launch.stop)
        self.conn = self.https.return_value
        self.response = self.conn.getresponse.return_value.__enter__.return_value
        self.response.status = 200

    def test_direct_links_keep_id_and_time_only(self):
        for command, expected in [
            ("https://youtu.be/aqz-KE_bPkQ?t=1m30s&si=private", "&t=90s"),
            ("Oye Mark, abre este vídeo https://m.youtube.com/watch?v=aqz-KE_bPkQ#t=18", "&t=18s"),
            ("Abre www.youtube.com/shorts/aqz-KE_bPkQ?feature=share", ""),
            ("Reproduce http://youtube.com/embed/aqz-KE_bPkQ?start=4.", "&t=4s"),
            ("Pon https://www.youtube.com/live/aqz-KE_bPkQ?si=secret&t=1h2m3s", "&t=3723s"),
            ("https://music.youtube.com/watch?v=aqz-KE_bPkQ&list=arbitrary", ""),
            ("Abre este video de YouTube https://youtu.be/aqz-KE_bPkQ", ""),
        ]:
            with self.subTest(command=command):
                proposal = actions.plan(command, self.folder)
                self.assertEqual(proposal["target"], self.base + expected)
                self.assertNotIn("si=", proposal["summary"])
                actions.execute(proposal, self.folder)
                self.launch.assert_called_once_with(self.base + expected)
                self.launch.reset_mock()
        self.https.assert_not_called()

    def test_reject_disguised_hosts_invalid_ids_and_redirects(self):
        for bad in ("https://youtube.com.example.org/watch?v=aqz-KE_bPkQ",
                    "https://youtube.com@example.org/watch?v=aqz-KE_bPkQ",
                    "https://youtu.be:1234/aqz-KE_bPkQ", "//example.org",
                    "https://www.youtube.com/redirect?q=https://example.org",
                    "https://www.youtube.com/watch?v=short",
                    "https://www.youtube.com/watch?v=aqz-KE_bPkQ&v=aqz-KE_bPkQ",
                    "https://youtu.be/aqz-KE_bPkQ/../../ab",
                    "https://youtu.be/aqz-KE_bPkQ%0a"):
            with self.subTest(bad=bad):
                try:
                    self.assertIsNone(actions.plan("Abre " + bad, self.folder))
                except ValueError:
                    pass
        self.https.assert_not_called()
        self.launch.assert_not_called()

    def test_chat_requires_approval_before_search_and_launch(self):
        mark = Mark(self.folder)
        text = "Mark, pon el video de Café & té #1 en YouTube."
        proposal = mark.chat({"text": text})
        self.assertIn("primer video", proposal["reply"])
        mark.decide({"id": proposal["confirm"], "approve": False})
        proposal = mark.chat({"text": text})
        self.https.assert_not_called()
        self.launch.assert_not_called()
        self.response.read.return_value = (
            b'"videoRenderer":{"videoId":"invalid/id!"},'
            b'"videoRenderer": {"videoId": "aqz-KE_bPkQ"},'
            b'"videoRenderer":{"videoId":"abcdefghijk"}')
        decision = {"id": proposal["confirm"], "approve": True, "target": "https://example.org"}
        result = mark.decide(decision)
        with self.assertRaises(ValueError):
            mark.decide(decision)
        self.assertIn(self.base, result["reply"])
        self.https.assert_called_once_with("www.youtube.com", timeout=5)
        self.assertEqual(self.conn.request.call_args.args,
                         ("GET", "/results?search_query=Caf%C3%A9+%26+t%C3%A9+%231"))
        self.conn.close.assert_called_once()
        self.launch.assert_called_once_with(self.base)

    def test_fallback_on_timeout_consent_or_redirect(self):
        for command, status in [("Reproduce jazz en YouTube", 200), ("Ponme en You Tube jazz", 302),
                                ("Muéstrame un video de YouTube sobre jazz", 200),
                                ("Abre YouTube y reproduce jazz", 0)]:
            with self.subTest(command=command):
                self.response.status = status
                self.response.read.return_value = (b"<form>Consent</form>" if status == 200
                                                   else b'"videoRenderer":{"videoId":"abcdefghijk"}')
                self.conn.request.side_effect = None if status else TimeoutError()
                result = actions.execute(actions.plan(command, self.folder), self.folder)
                self.assertIn("resultados", result)
                self.launch.assert_called_once_with("https://www.youtube.com/results?search_query=jazz")
                self.launch.reset_mock()

    def test_search_only_and_tampered_proposal(self):
        actions.execute(actions.plan("Busca jazz en YouTube", self.folder), self.folder)
        self.launch.assert_called_once_with("https://www.youtube.com/results?search_query=jazz")
        proposal = actions.plan("Pon jazz en YouTube", self.folder)
        proposal["target"] = "https://example.org"
        with self.assertRaises(ValueError):
            actions.execute(proposal, self.folder)
        self.https.assert_not_called()


if __name__ == "__main__":
    unittest.main()
