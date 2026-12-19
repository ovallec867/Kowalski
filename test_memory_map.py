import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import memory_map
from memory import Memory


class MemoryMapTests(unittest.TestCase):
    def setUp(self):
        base = TemporaryDirectory()
        self.addCleanup(base.cleanup)
        self.vault = Path(base.name).resolve() / "Mi bóveda"
        self.vault.mkdir()

    def note(self, name, text=""):
        path = self.vault / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text, encoding="utf-8")
        return path

    def links(self):
        data = memory_map.graph(self.vault)
        return {(data["notes"][a], data["notes"][b]) for a, b in data["links"]}

    def test_targets_and_backlinks_without_leaking_contents(self):
        self.note("Plan.md", "Mensaje privado [[Notas/Café#Grano|alias]] [[café]] [[Plan]] "
                  "[link](Notas/Caf%C3%A9.md#origen) [[Olvidada]]")
        self.note("Notas/Café.md", "![Ver](../Plan.md) [⬆](../Plan.md) ![[Más notas#^id]]")
        self.note("Más notas.MD", "[[Plan.md]]")
        self.assertEqual(self.links(), {("Plan.md", "Notas/Café.md"), ("Notas/Café.md", "Plan.md"),
                                        ("Notas/Café.md", "Más notas.MD"), ("Más notas.MD", "Plan.md")})
        data = memory_map.graph(self.vault)
        self.assertEqual(len(data["links"]), 4)
        for text in ("privado", "alias", "Olvidada", str(self.vault)):
            self.assertNotIn(text, json.dumps(data, ensure_ascii=False))

    def test_links_are_local_and_not_code(self):
        self.note("Otro.md")
        self.note("Mapa.md", "`[[Otro]]` [web](https://Otro.md) [[../Otro]]\n"
                  "<!-- [[Otro]] -->\n    [[Otro]]\n~~~md\n[[Otro]]\n~~~\n```\n[[Otro]]\n```")
        self.assertFalse(self.links())

    def test_ambiguous_names_and_external_edits(self):
        self.note("A/Ideas.md")
        self.note("B/Ideas.md")
        self.note("A/Mapa.md", "[[Ideas]]")
        tip = self.note("Enlace.md", "[[Ideas]]")
        self.assertEqual(self.links(), {("A/Mapa.md", "A/Ideas.md")})
        tip.write_text("[[B/Ideas]]", encoding="utf-8")
        self.assertIn(("Enlace.md", "B/Ideas.md"), self.links())

    def test_memory_wikilink_and_archival(self):
        self.note("Café.md")
        memory = Memory(self.vault)
        memory.handle("Recuerda elegir [[Café]]")
        self.assertEqual(self.links(), {("Kowalski/Recuerdos.md", "Café.md")})
        memory.handle("Olvida " + memory.overview()["notes"][0]["id"])
        self.assertFalse(self.links())

    def test_non_notes_private_paths_and_limits(self):
        self.note("Texto.txt")
        self.note(".obsidian/Privado.md")
        self.note(".oculta.md")
        self.note("secrets/clave.md")
        self.note("mis Contraseñas.md")
        self.note("Gigante.md", "x" * 33)
        self.note("visible.md")
        with patch.object(memory_map, "_MAX_NOTE", 32):
            data = memory_map.graph(self.vault)
            self.assertEqual(data["notes"], ["visible.md"])
            self.assertEqual(data["skipped"], 1)
        with patch.object(memory_map, "_MAX_NOTES", 1):
            data = memory_map.graph(self.vault)
            self.assertEqual(len(data["notes"]), 1)
            self.assertTrue(data["partial"])
        with patch.object(memory_map, "_MAX_ENTRIES", 0):
            self.assertTrue(memory_map.graph(self.vault)["partial"])

    def test_unsupported_encoding_and_busy(self):
        self.note("roto.md").write_bytes(b"\xff")
        self.assertEqual(memory_map.graph(self.vault)["skipped"], 1)
        with memory_map._LOCK, self.assertRaises(ValueError):
            memory_map.graph(self.vault)

    def test_api_uses_configured_vault_and_rejects_stale_views(self):
        from mark import Mark
        app = Mark(self.vault.parent / "mark")
        self.note("Viaje.md", "[[Hotel]]")
        self.note("Hotel.md")
        old = app.config["vault"]
        with self.assertRaises(ValueError):
            app.dispatch("/api/memory/map", {"vault": str(self.vault)})
        app.configure({**app.config, "vault": str(self.vault)})
        with self.assertRaises(ValueError):
            app.dispatch("/api/memory/map", {"vault": old})
        result = app.dispatch("/api/memory/map", {"vault": str(self.vault)})
        self.assertEqual(result["notes"], ["Hotel.md", "Viaje.md"])
        self.assertEqual(result["links"], [(1, 0)])
        self.assertNotIn("Viaje", app.memory.context("Viaje"))

    def test_symlinks_and_hardlinks(self):
        other = self.vault.parent / "ajena"
        other.mkdir()
        hidden = other / "fuera.md"
        hidden.write_text("privado", encoding="utf-8")
        try:
            (self.vault / "otra").symlink_to(other, target_is_directory=True)
            (self.vault / "sigue.md").symlink_to(hidden)
            os.link(hidden, self.vault / "doble.md")
        except OSError as exc:
            self.skipTest(str(exc))
        self.assertFalse(memory_map.graph(self.vault)["notes"])
        with self.assertRaises(ValueError):
            memory_map.graph(self.vault / "otra")


if __name__ == "__main__":
    unittest.main()
