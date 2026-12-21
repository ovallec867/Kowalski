"""El doble de la isla es un proceso Python real, sin entorno gráfico ni red."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import island_bridge as bridge


_PLAYER = """
import json
from pathlib import Path
import sys

def emit(event):
    print(json.dumps(dict(event=event)), flush=True)

emit("ready")
for line in sys.stdin:
    obj = json.loads(line)
    if obj.get("close"):
        break
    if obj["state"] == "ended":
        emit("close")
        break
    if obj["state"] == "playing":
        Path(__file__).with_suffix(".json").write_text(line, encoding="utf-8")
        for event in ("toggle", "unrecognized", "forward", "back"):
            emit(event)
"""


class TestDesktopIsland(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.script = Path(tmp.name) / "Isla con tilde á.py"
        self.script.write_text(_PLAYER, encoding="utf-8")
        mock = patch.object(bridge, "_WINDOW", self.script)
        mock.start()
        self.addCleanup(mock.stop)
        self.island = bridge.DesktopIsland()
        self.addCleanup(self.island.close)

    def open(self):
        return self.island.request({"op": "open"})["session"]

    def sync(self, session, **kwargs):
        request = dict(op="sync", session=session, title="El Rey", state="paused", time=4, duration=80)
        return self.island.request({**request, **kwargs})

    def test_feedback_and_minimal_payload(self):
        session = self.open()
        received = self.sync(session, title="Vicente Fernández\n  El Rey", state="playing",
                             token="confidencial", url="omitida", close=True)["events"]
        deadline = time.monotonic() + 3
        while len(received) < 3 and time.monotonic() < deadline:
            time.sleep(.01)
            received.extend(self.sync(session)["events"])
        self.assertEqual(received, ["toggle", "forward", "back"])
        self.assertEqual(self.sync(session), {"closed": False, "events": []})
        message = self.script.with_suffix(".json").read_text(encoding="utf-8")
        self.assertIn("Vicente Fernández El Rey", message)
        for private in (session, "confidencial", "omitida", "close"):
            self.assertNotIn(private, message)

    def test_single_window_and_stale_session(self):
        with ThreadPoolExecutor(2) as pool:
            attempts = [pool.submit(self.open) for _ in range(2)]
        self.assertEqual(sum(isinstance(t.exception(), ValueError) for t in attempts), 1)
        token, = [t.result() for t in attempts if not t.exception()]
        self.assertTrue(self.island.request(dict(op="close", session=token))["closed"])
        new = self.open()
        self.assertNotEqual(token, new)
        self.assertTrue(self.sync(token)["closed"])
        self.island.request(dict(op="close", session=token))
        self.assertFalse(self.sync(new)["closed"])

    def test_native_close_and_timeout(self):
        session = self.open()
        self.sync(session, state="ended")
        self.island._window.monitor.join(timeout=3)
        self.assertTrue(self.sync(session)["closed"])
        with patch.object(bridge, "_HEARTBEAT", .15):
            session = self.open()
            self.sync(session)
            self.island._window.monitor.join(timeout=3)
            self.assertIsNotNone(self.island._window.process.poll())
            self.assertTrue(self.sync(session)["closed"])

    def test_validation(self):
        session = self.open()
        for fields in ({"state": "shutdown"}, {"title": "a" * 501}, {"title": []}, {"time": True},
                       {"time": -1}, {"duration": "2"}, {"time": float("nan")}, {"duration": float("inf")}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.sync(session, **fields)
        for payload in (None, {}, {"op": "unknown"}, {"op": "close"}, {"op": "sync", "session": "ñ"}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                self.island.request(payload)
        self.assertFalse(self.sync(session)["closed"])

    def test_missing_tk_and_hung_process(self):
        self.script.write_text("raise ImportError('Tk')", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "Tkinter"):
            self.open()
        self.script.write_text("import time\ntime.sleep(20)", encoding="utf-8")
        with patch.multiple(bridge, _STARTUP=.15, _GRACE=.1), self.assertRaisesRegex(RuntimeError, "Tkinter"):
            self.open()
        self.assertIsNotNone(self.island._window.process.poll())


if __name__ == "__main__":
    unittest.main()
