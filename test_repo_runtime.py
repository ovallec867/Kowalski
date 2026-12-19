"""Pruebas de la compilación opcional. La suite normal no necesita Docker ni red."""
import base64
import hashlib
import io
import json
import os
import tarfile
from time import monotonic
import unittest
from unittest.mock import patch

import repo_runtime as runtime


def fixture(payload=b"package", **overrides):
    app = {"name": "demo", "version": "1.0.0", "devDependencies": {"vite": "6.1.0"},
           "scripts": {"postinstall": "exit 1", "build": "exit 1"}}
    item = {"version": "6.1.0", "dev": True,
            "resolved": "https://registry.npmjs.org/vite/-/vite-6.1.0.tgz",
            "integrity": "sha512-" + base64.b64encode(hashlib.sha512(payload).digest()).decode()}
    item.update(overrides)
    lock = {"lockfileVersion": 3, "packages": {"": app, "node_modules/vite": item}}
    return {"index.html": b"<p>Prueba</p>", "package.json": json.dumps(app).encode(),
            "package-lock.json": json.dumps(lock).encode()}


class ViteTests(unittest.TestCase):
    def test_review_is_local_and_non_mutating(self):
        with patch("repo_runtime.shutil.which") as docker, patch("repo_runtime.build_opener") as npm:
            files = fixture()
            ok, summary = runtime.vite_plan(files)
            self.assertTrue(ok)
            self.assertIn("Docker", summary)
            self.assertEqual(files, fixture())
            npm.assert_not_called()
            docker.assert_not_called()

    def test_no_untrusted_registries_links_or_bundled_configuration(self):
        bad = [fixture(resolved=url) for url in (
            "https://registry.npmjs.org.ejemplo.net/vite/-/x.tgz",
            "http://registry.npmjs.org/vite/-/x.tgz",
            "https://registry.npmjs.org/otro/-/x.tgz",
            "file:///secret", "https://127.0.0.1:9000",
            "https://registry.npmjs.org/vite/-/vite-x.tgz?a=1",
        )]
        bad += [fixture(link=True), fixture(integrity=""), fixture(resolved=[]),
                fixture() | {"package-lock.json": b"{}"},
                fixture() | {"package.json": b'{"dependencies":{"vite":"github:user/repo"}}'}]
        bad += [fixture() | {name: b""} for name in (
            "node_modules/demo.js", ".npmrc", ".env.local", "../unsafe", "a\\b", ".git/config")]
        with patch("repo_runtime.shutil.which") as docker:
            for files in bad:
                self.assertFalse(runtime.vite_plan(files)[0])
                with self.assertRaises(RuntimeError):
                    runtime.build_vite(files)
            docker.assert_not_called()

    def test_missing_docker_does_not_execute_a_local_build(self):
        with patch("repo_runtime.shutil.which", return_value=None), patch("subprocess.Popen") as call:
            with self.assertRaisesRegex(RuntimeError, "Docker"):
                runtime.build_vite(fixture())
            call.assert_not_called()

    def test_package_integrity_and_no_redirect(self):
        item = runtime._check(fixture())["node_modules/vite"]
        with self.assertRaises(RuntimeError):
            runtime._NoRedirect().redirect_request()
        with patch("repo_runtime.build_opener") as opener:
            for payload in (b"package", b"other"):
                response = io.BytesIO(payload)
                response.status = 200
                opener.return_value.open.return_value = response
                if payload == b"package":
                    self.assertEqual(runtime._fetch(item, monotonic()+1), payload)
                else:
                    with self.assertRaisesRegex(RuntimeError, "integridad"):
                        runtime._fetch(item, monotonic()+1)

    def test_output_is_untrusted_and_bounded(self):
        for unsafe in ("../../d", "/tmp/d", "a\\b", "NUL", "INDEX.HTML", "index.html"):
            output = io.BytesIO()
            runtime._write(output, "index.html", b"hola")
            runtime._write(output, unsafe, b"otro")
            runtime._write(output, "", b"")
            output.seek(0)
            with self.assertRaises(RuntimeError):
                runtime._read_site(output)
        for data in (b"x", runtime._FRAME.pack(1, 999999999), runtime._FRAME.pack(1, 3)+b"xx"):
            with self.assertRaises(RuntimeError):
                runtime._read_site(io.BytesIO(data))

    @unittest.skipUnless(os.environ.get("KOWALSKI_TEST_DOCKER") == "1", "Docker opcional")
    def test_container_with_local_fixture(self):
        js = b"""
        const fs = require('fs'), os = require('os');
        if (!process.getuid() || fs.existsSync('/var/run/docker.sock')) process.exit(2);
        if (Object.keys(os.networkInterfaces()).some(k => k !== 'lo')) process.exit(3);
        if (process.env.HTTP_PROXY || process.env.https_proxy) process.exit(4);
        fs.mkdirSync('/job/site');
        fs.copyFileSync('index.html','/job/site/index.html');
        """
        payload = io.BytesIO()
        with tarfile.open(fileobj=payload, mode="w:gz") as archive:
            for path, data in (("bin/vite.js", js), ("package.json", b'{"name":"vite","version":"6.1.0"}')):
                info = tarfile.TarInfo("package/" + path)
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
        files = fixture(payload.getvalue())
        with patch("repo_runtime._fetch", return_value=payload.getvalue()):
            result = runtime.build_vite(files)
        self.assertEqual(result, {"index.html": files["index.html"]})
