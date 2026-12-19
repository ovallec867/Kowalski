"""Las bajas del catálogo se conservan y respetan la selección de especialistas."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import brain
from registry import Registry


class TestDeleteAgent(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.catalog = Registry(self.home)
        offline = patch("brain.models", return_value=[])
        offline.start()
        self.addCleanup(offline.stop)

    def test_custom_deletion_keeps_private_model(self):
        state = self.catalog.save_model(dict(revision=0, name="Modelo", provider="openai",
                                             model="chat", endpoint="https://example.org/v1",
                                             token="private-key"))
        key = state["models"][0]["id"]
        state = self.catalog.save_agent(dict(revision=1, name="Nora", role="Finanzas",
                                             description="Prepara presupuestos.", model=key))
        agent = state["agents"][-1]["id"]
        deleted = self.catalog.delete_agent(dict(revision=2, id=agent))
        self.assertEqual(3, deleted["revision"])
        self.assertEqual(Registry(self.home).snapshot(), deleted)
        self.assertEqual(state["models"], deleted["models"])
        self.assertTrue(deleted["models"][0]["has_token"])
        self.assertNotIn("private-key", json.dumps(deleted))
        self.assertNotIn("Nora", self.catalog.agent_names())
        self.assertEqual([], deleted["templates"])
        with self.assertRaises(ValueError):
            self.catalog.save_agent(dict(revision=2, id=agent, name="Nora2"))
        with self.assertRaises(ValueError):
            self.catalog.save_agent(dict(revision=3, id=agent, name="Nora2"))

    def test_only_mark_required_even_after_renaming(self):
        self.catalog.save_agent(dict(revision=0, id="mark", name="Coordinador"))
        for revision, agent in enumerate(brain.default_agents()[1:], 1):
            self.catalog.delete_agent(dict(revision=revision, id=agent["id"]))
        self.assertEqual(["Coordinador"], Registry(self.home).agent_names())
        self.assertEqual([], brain._route("@equipo", "", self.catalog.snapshot()["agents"]))
        for data in (None, {}, {"revision": True, "id": "mark"}, {"revision": 6, "id": ["x"]},
                     {"revision": 6, "id": "mark"}, {"revision": 6, "id": "ada"}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.catalog.delete_agent(data)
        self.assertEqual(6, self.catalog.snapshot()["revision"])

    def test_removed_agent_no_longer_receives_messages(self):
        agents = self.catalog.delete_agent(dict(revision=0, id="ada"))["agents"]
        for text in ("@equipo", "programar plan video"):
            selected = [a["id"] for a in brain._route(text, "", agents)]
            self.assertNotIn("ada", selected)
            self.assertEqual(["vega", "luna"], selected[:2])
        with patch("brain._catalog", side_effect=AssertionError):
            self.assertIn("no está disponible", self.catalog.answer("@Ada crea un plan", [], "")["reply"])

    def test_missing_vision_fails_locally_and_can_be_restored(self):
        deleted = self.catalog.delete_agent(dict(revision=0, id="iris"))
        self.assertEqual(["iris"], [a["id"] for a in deleted["templates"]])
        with patch("brain._catalog", side_effect=AssertionError):
            result = self.catalog.answer("¿Qué ves?", [], "", image="/9j/")
            self.assertIn("Restaura Iris", result["reply"])
        for key in ("mark", "bruno", "unknown"):
            with self.assertRaises(ValueError):
                self.catalog.save_agent(dict(revision=1, restore=key))
        restored = self.catalog.save_agent(dict(revision=1, restore="iris", name="Visión"))
        self.assertEqual([], restored["templates"])
        self.assertEqual("Visión", brain._route("hola", "/9j/", restored["agents"])[0]["name"])

    def test_stale_delete_does_not_undo_a_concurrent_edit(self):
        changed = self.catalog.save_agent(dict(id="vega", revision=0, name="Clara"))
        with self.assertRaises(ValueError):
            self.catalog.delete_agent(dict(id="vega", revision=0))
        self.assertEqual(changed, self.catalog.snapshot())


if __name__ == "__main__":
    unittest.main()
