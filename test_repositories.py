"""Biblioteca de GitHub. Archivos de prueba en memoria, sin tráfico de red."""
import http.client
import io
import json
from pathlib import Path
import sqlite3
import stat
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit
import zipfile

import brain
import mark
import repo_review as review
from repositories import _package, chat_link
from test_repo_runtime import fixture


def zip_entries(*paths):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for path in paths:
            archive.writestr(path, b"ok")
    return buf.getvalue()


class ReviewTests(unittest.TestCase):
    def test_urls_and_conversation(self):
        for link in ("github.com/team/demo", "https://github.com/team/demo.git/",
                     "Prueba este repositorio https://github.com/team/demo"):
            self.assertEqual(chat_link(link), "https://github.com/team/demo")
        self.assertEqual(chat_link("Mis repositorios"), "")
        self.assertIsNone(chat_link("Recuerda que quiero probar GitHub"))
        for link in ("https://github.com.ejemplo.org/team/demo", "https://github.com/team/../", "ftp://github.com/user/repo",
                     "https://127.0.0.1/a/b", "https://user:pass@github.com/a/b", "https://github.com/a/b?token=x",
                     "https://github.com/a/b#c", "https://github.com/a/b/tree/main", None, ["github.com/a/b"]):
            with self.subTest(link=link), self.assertRaises(ValueError):
                review.canonical(link)

    def test_published_site_is_only_a_link(self):
        with patch("repo_review.urllib.request.build_opener") as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            for value, expected in [({"homepage": "https://example.org/demo"}, "https://example.org/demo"),
                                    ({"has_pages": True}, "https://owner.github.io/demo/"),
                                    ({"homepage": "javascript:bad"}, ""), ({"homepage": "https://local.internal"}, ""),
                                    ({"homepage": "http://127.0.0.1/service"}, "")]:
                response.read.return_value = json.dumps(value).encode()
                self.assertEqual(review.homepage("https://github.com/owner/demo"), expected)
                self.assertEqual(opener.return_value.open.call_args.args[0].full_url, "https://api.github.com/repos/owner/demo")

    def test_untrusted_archives(self):
        link = zipfile.ZipInfo("demo/link")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        samples = [zip_entries(link), zip_entries("root/a", "root/A"), zip_entries("root/a", "other/b"),
                   zip_entries("root/../test"), zip_entries("root/sub\\file"), zip_entries("root/.git/config"),
                   zip_entries("root/CON.txt"), zip_entries("root/C:/file"), zip_entries("/root/file"), b"bad"]
        for blob in samples:
            with self.assertRaises(review.Blocked):
                review.unpack(blob)
        with patch.object(review, "MAX_FILE", 1), self.assertRaises(review.Blocked):
            review.unpack(zip_entries("root/big"))
        self.assertEqual(review.unpack(zip_entries("root/nested/document.md")), {"nested/document.md": b"ok"})

    def test_classification_and_compatible_agents(self):
        agents = brain.default_agents()
        self.assertEqual(review.classify("a/ffmpeg-studio", {}), "edición de vídeo")
        self.assertEqual(review.recommend("seguridad defensiva", agents)["recommended"], "ada")
        self.assertFalse(review.recommend("marketing", agents)["recommended"])
        for topic, *_ in review.TOPICS:
            with self.subTest(topic=topic):
                custom = dict(review.recommend(topic, agents)["suggestion"], id="new")
                self.assertEqual(review.recommend(topic, [custom])["recommended"], "new")
        agents += [dict(id="a1", role="Publicidad", name="Nóra", description=""), dict(
            id="a2", role="Marketing SEO y ventas", name="Ana", description="Contenido para leads")]
        suggestion = review.recommend("marketing", agents)
        self.assertEqual(suggestion["recommended"], "a2")
        self.assertNotEqual(suggestion["suggestion"]["name"], "Nora")

    def test_choose_static_site_or_guide(self):
        web = {"index.html": b"<b>Hola</b>", "package.json": b'{"name":"demo"}'}
        self.assertEqual(review.inspect("a/b", web)["kind"], "static")
        self.assertEqual(review.inspect("a/b", web | {"program.exe": b"MZ"})["kind"], "guide")
        self.assertEqual(review.inspect("a/b", {"index.html": b'<script src="src/index.tsx"></script>'})["kind"], "guide")
        self.assertEqual(review.inspect("a/b", web | {".env": b"token"})["stage"], "blocked")
        self.assertEqual(review.inspect("a/b", {"install.sh": b"curl url | sh"})["stage"], "blocked")


class RepositoryFlow(unittest.TestCase):
    def setUp(self):
        profile = tempfile.TemporaryDirectory()
        self.addCleanup(profile.cleanup)
        self.home = Path(profile.name)
        self.app = mark.Mark(self.home)
        self.addCleanup(self.app.repositories.close)
        self.api = self.app.repositories.request
        self.url = "https://github.com/owner/video"

    def finished(self, item):
        for _ in range(300):
            for row in self.api("", {})["items"]:
                if row["id"] == item["id"] and row["stage"] not in ("installing", "reviewing"):
                    return row
            time.sleep(.01)
        self.fail("La preparación no terminó")

    def review(self, files):
        with patch("repo_review.download", return_value=_package(files)):
            start = self.api("/review", {"url": self.url})
            return self.finished(start)

    def test_review_confirm_and_persist(self):
        status = self.app.chat({"text": "Mark, revisa " + self.url})
        self.assertEqual(status["repository"], self.url)
        item = self.review({"docs/index.html": b"<h1>Taller</h1>"})
        self.assertEqual(item["stage"], "ready")
        self.assertEqual(item["kind"], "static")
        self.assertNotIn("digest", item)
        self.assertEqual(self.api("/review", {"url": self.url+".git"})["id"], item["id"])
        key = dict(id=item["id"])
        with self.assertRaises(ValueError):
            self.api("/open", key)
        with self.assertRaises(ValueError):
            self.api("/install", dict(key, agent="ada"))
        with self.assertRaises(ValueError):
            self.api("/install", dict(key, agent="inventado", confirm=True))
        result = self.api("/install", dict(key, agent="ada", confirm=True))
        self.assertEqual(result["stage"], "installed")
        self.assertIn("owner/video", self.app.repositories.context("@Ada ¿Qué proyectos tengo?"))
        self.assertFalse(self.app.repositories.context("@Luna Hola"))
        reopened = mark.Mark(self.home)
        self.assertEqual(reopened.repositories.request("", {})["items"][0]["agent"], "ada")
        with patch("brain.models", return_value=[]):
            self.app.dispatch("/api/catalog/agent/delete", dict(id="ada", revision=0))
        self.assertFalse(self.api("", {})["items"][0]["agent"])
        self.assertEqual(self.api("/install", dict(key, agent="luna", confirm=True))["agent"], "luna")
        with self.assertRaises(ValueError):
            self.api("/remove", key)
        self.api("/remove", dict(key, confirm=True))
        self.assertFalse(self.api("", {})["items"])

    def test_concurrent_reviews_do_not_block_chat_or_duplicate(self):
        gate = threading.Event()
        def pending(_):
            gate.wait(timeout=2)
            return _package({"README.md": b"video"})
        with patch("repo_review.download", side_effect=pending) as mock:
            item = self.api("/review", dict(url=self.url))
            self.assertEqual(self.api("/review", dict(url=self.url))["id"], item["id"])
            with self.assertRaises(ValueError):
                self.api("/remove", dict(id=item["id"], confirm=True))
            self.assertEqual(self.app.chat(dict(text="2+3"))["reply"], "5")
            gate.set()
            self.assertEqual(self.finished(item)["stage"], "ready")
            mock.assert_called_once()

    def test_blocked_copy_not_retained(self):
        item = self.review({".env": b"ignored"})
        self.assertEqual(item["stage"], "blocked")
        with self.assertRaises(ValueError):
            self.api("/install", dict(id=item["id"], agent="mark", guide=True, confirm=True))
        with sqlite3.connect(self.app.repositories.path) as db:
            self.assertFalse(db.execute("SELECT archive FROM projects").fetchone()[0])

    def test_incomplete_build_allows_guide_without_docker(self):
        item = self.review(fixture())
        key = dict(id=item["id"], agent="mark", confirm=True)
        self.assertEqual(item["kind"], "vite")
        with patch("repo_runtime.build_vite", side_effect=RuntimeError("Falta Docker")):
            self.assertEqual(self.finished(self.api("/install", key))["stage"], "error")
        self.assertEqual(self.api("/install", dict(key, guide=True))["kind"], "guide")

    def test_tamper_and_corrupt_database(self):
        item = self.review({"README.md": b"example"})
        with sqlite3.connect(self.app.repositories.path) as db:
            db.execute("UPDATE projects SET archive=?", (b"otra copia",))
        with self.assertRaisesRegex(ValueError, "cambió"):
            self.api("/install", dict(id=item["id"], agent="ada", confirm=True))
        self.app.repositories.path.write_bytes(b"corrupt")
        reopened = mark.Mark(self.home)
        self.assertEqual(reopened.repositories.context("@Mark hola"), "")
        self.assertEqual(reopened.chat({"text":"17 + 2"})["reply"], "19")
        with self.assertRaises(RuntimeError):
            reopened.repositories.request("", {})

    def test_second_opinion_is_local_and_only_advisory(self):
        item = self.review({"README.md": b"PRIVATE_FILE", "package.json": b"{}"})
        with patch("brain.models", return_value=["qwen3:4b"]) as models, \
                patch("brain._choose", return_value="qwen3:4b"), patch("brain._chat", return_value="Texto") as chat:
            answer = self.app.dispatch("/api/repositories/opinion", dict(id=item["id"]))
        models.assert_called_once()
        self.assertEqual(answer, {"opinion": "Texto"})
        self.assertEqual(chat.call_args.args[0]["provider"], "ollama")
        self.assertNotIn("PRIVATE_FILE", repr(chat.call_args))
        self.assertEqual(self.api("", {})["items"][0]["stage"], "ready")

    def test_separate_viewer_guards_and_permissions(self):
        item = self.review({"demo.py": b"def hello(): return 'hi'"})
        key = dict(id=item["id"])
        self.api("/install", dict(key, agent="ada", confirm=True))
        url = urlsplit(self.api("/open", key)["url"])
        self.assertEqual(url.hostname, "127.0.0.1")
        def request(method, name, headers):
            conn = http.client.HTTPConnection(url.netloc, timeout=2)
            try:
                conn.request(method, url.path+name, json.dumps({}), headers)
                with conn.getresponse() as res:
                    return res.status, res.getheader("Content-Security-Policy"), res.read()
            finally:
                conn.close()
        self.assertEqual(request("GET", "project", {"Host": "other"})[0], 403)
        self.assertEqual(request("GET", "files/../", {})[0], 404)
        status, policy, data = request("GET", "project", {})
        self.assertEqual(status, 200)
        self.assertIn("frame-ancestors 'none'", policy)
        self.assertEqual(json.loads(data)["forms"][0]["name"], "demo.hello")
        with patch("repo_forms.invoke") as run:
            headers = {"Content-Type": "application/json", "Origin": "http://another"}
            self.assertEqual(request("POST", "run", headers)[0], 403)
            headers["Origin"] = "http://"+url.netloc
            self.assertEqual(request("POST", "run", headers)[0], 400)
            run.assert_not_called()
