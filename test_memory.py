from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from memory import Memory


class MemoryTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.vault = Path(directory.name).resolve() / "Mi bóveda"
        self.memory = Memory(self.vault)
        self.root = self.vault / "Kowalski"

    def test_notes_search_archive_and_restart(self):
        self.assertIsNone(self.memory.handle("Abre YouTube"))
        self.assertEqual(self.memory.overview(), {"notes": [], "tasks": []})
        self.memory.handle("Recuerda que trabajo en Bogotá")
        self.memory.handle("Guarda una nota: mi color favorito es rojo")
        fresh = Memory(self.vault)
        notes = fresh.overview()["notes"]
        self.assertEqual([n["text"] for n in notes], ["mi color favorito es rojo", "trabajo en Bogotá"])
        for query in ("Busca en mis notas Bogota", "¿Qué recuerdas de Bogotá?"):
            found = fresh.handle(query)
            self.assertIn("Bogotá", found)
            self.assertNotIn("rojo", found)
        self.assertIn("rojo", fresh.handle("¿Qué sabes de mí?"))
        self.assertIn("archivado", fresh.handle("Olvida " + notes[1]["id"]))
        self.assertNotIn("Bogotá", fresh.context("Bogotá"))
        self.assertNotIn("Bogotá", fresh.handle("¿Qué recuerdas?"))
        self.assertIn("#archivado", (self.root / "Recuerdos.md").read_text(encoding="utf-8"))

    def test_tasks_editable_in_obsidian(self):
        self.memory.handle("Añade una tarea: llevar el café.")
        path = self.root / "Tareas.md"
        data = path.read_text(encoding="utf-8")
        row, = self.memory.overview()["tasks"]
        self.assertIn("- [ ] llevar el café. ^km-" + row["id"], data)
        path.write_text(data.replace("[ ]", "[X]") + "Apunte manual\n", encoding="utf-8")
        self.assertTrue(self.memory.overview()["tasks"][0]["done"])
        self.assertNotIn("café", self.memory.context("café"))
        self.memory.handle("Reabre la tarea " + row["id"])
        self.assertIn("café", self.memory.context("café"))
        self.assertIn("☐", self.memory.handle("Mis tareas"))
        self.memory.handle("Completa la tarea llevar el cafe")
        self.assertIn("✓", self.memory.handle("¿Qué tareas tengo?"))
        self.assertNotIn("café", self.memory.handle("Tareas pendientes"))
        self.assertIn("Apunte manual", path.read_text(encoding="utf-8"))

    def test_ambiguous_title_and_wrong_identifier(self):
        self.memory.handle("Tarea: llamar al médico")
        self.memory.handle("Nueva tarea llamar al médico")
        self.assertIn("varias", self.memory.handle("Completa tarea llamar al medico"))
        self.assertIn("No encontré", self.memory.handle("Completa tarea inválida"))
        self.assertFalse(any(t["done"] for t in self.memory.overview()["tasks"]))

    def test_lessons_and_context_rank(self):
        self.memory.handle("Recuerda que me gusta el chocolate")
        for number in range(9):
            self.memory.handle(f"Anota dato número {number}")
        self.memory.handle("Enseña a @Ada: usa pruebas")
        self.memory.handle("Enséñale a Luna que escriba en verso")
        with self.assertRaises(ValueError):
            self.memory.handle("Entrena a Desconocido: hola")
        context = self.memory.context("Dame chocolate")
        self.assertIn("@Ada: usa pruebas", context)
        self.assertIn("@Luna: escriba en verso", context)
        self.assertIn("chocolate", context)
        self.assertNotIn("dato número 0", context)

    def test_journal_separate_and_literal(self):
        self.assertFalse((self.root / "Diario").exists())
        self.memory.journal("user", "¡Hola!")
        self.memory.journal("assistant", "## Ejemplo\n![](https://example.org)")
        path, = (self.root / "Diario").glob("*.md")
        data = path.read_text(encoding="utf-8")
        self.assertIn("Tú", data)
        self.assertIn("Mark", data)
        self.assertIn("    ## Ejemplo\n    ![]", data)
        self.assertFalse(self.memory.context("Ejemplo"))

    def test_foreign_file_never_overwritten(self):
        path = self.root / "Recuerdos.md"
        path.write_text("Texto previo", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.memory.handle("Anota algo")
        self.assertEqual(path.read_text(encoding="utf-8"), "Texto previo")

    def test_symlinks_rejected(self):
        other = self.vault.parent / "ajena"
        other.mkdir()
        try:
            (self.root / "Diario").symlink_to(other, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        with self.assertRaises(ValueError):
            self.memory.journal("user", "Privado")
        (self.root / "Tareas.md").symlink_to(other / "tarea.md")
        with self.assertRaises(ValueError):
            self.memory.handle("Tarea: llevar flores")
        with self.assertRaises(ValueError):
            Memory(self.root / "Diario" / "Subcarpeta")
        self.assertEqual(list(other.iterdir()), [])

    def test_concurrent_updates_and_multiline(self):
        with ThreadPoolExecutor(max_workers=4) as executor:
            memories = [Memory(self.vault) for _ in range(15)]
            list(executor.map(lambda m: m.handle("Recuerda A\n- B ^km-12345678"), memories))
        rows = self.memory.overview()["notes"]
        self.assertEqual(len({r["id"] for r in rows}), 15)
        self.assertTrue(all(r["text"] == "A - B ^km-12345678" for r in rows))
        with self.assertRaises(ValueError):
            self.memory.handle("Recuerda " + "a"*2001)


if __name__ == "__main__":
    unittest.main()
