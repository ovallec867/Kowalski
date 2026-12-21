"""Pruebas locales del origen del reproductor, sin contactar a YouTube."""
from concurrent.futures import ThreadPoolExecutor
import http.client
import unittest

from island_player import PlayerServer


class PlayerServerTests(unittest.TestCase):
    def setUp(self):
        self.parent = "http://127.0.0.1:8765"
        self.player = PlayerServer(self.parent)
        self.addCleanup(self.player.close)

    def request(self, path="/", **headers):
        conn = http.client.HTTPConnection(*self.player.server_address, timeout=3)
        try:
            conn.request("GET", path, headers=headers)
            with conn.getresponse() as result:
                return result.status, result.headers, result.read()
        finally:
            conn.close()

    def test_only_local_origin(self):
        for source in ("https://example.com", "http://127.0.0.1:8765/path", self.parent + "; script-src *",
                       "http://127.0.0.1:65536", "http://127.0.0.1:0"):
            with self.subTest(origin=source), self.assertRaises(ValueError):
                PlayerServer(source)

    def test_serve_only_two_static_files(self):
        self.player.start()
        self.assertEqual(self.request(Host="other.example")[0], 403)
        for path in ("/index.html", "/../mark.py", "/api/state", "/app.js", "/player.js?x=1"):
            self.assertEqual(self.request(path)[0], 404)
        status, headers, body = self.request("/player.js")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get_content_type(), "text/javascript")
        self.assertIn(b"youtube.com/iframe_api", body)

    def test_idempotent_start_and_isolation(self):
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(lambda _: self.player.start(), range(6)))
        self.assertEqual(self.player.origin, "http://127.0.0.1:" + str(self.player.server_port))
        status, headers, body = self.request()
        self.assertEqual(status, 200)
        self.assertIn(f'data-parent="{self.parent}"'.encode(), body)
        self.assertNotIn(b"https://", body)
        self.assertEqual(headers["Referrer-Policy"], "strict-origin")
        self.assertIn("microphone=()", headers["Permissions-Policy"])
        self.assertIsNone(headers["Access-Control-Allow-Origin"])
        policy = headers["Content-Security-Policy"]
        self.assertIn("default-src 'none'", policy)
        self.assertIn("frame-ancestors " + self.parent + ";", policy)
        self.assertIn("frame-src https://www.youtube-nocookie.com", policy)
        self.assertNotIn("unsafe-eval", policy)

    def test_close_before_start(self):
        self.player.close()
        with self.assertRaises(RuntimeError):
            self.player.start()


if __name__ == "__main__":
    unittest.main()
