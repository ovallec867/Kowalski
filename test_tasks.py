"""Pruebas de integración con la bóveda Markdown, sin Obsidian ni servidor."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from memory import Memory, _LOCK
from tasks import TaskStore


class TaskStoreTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.vault = Path(tmp.name).resolve()
        self.memory = Memory(self.vault)
        self.store = TaskStore(self.memory, _LOCK)
        self.path = self.memory.root / "Tareas.md"

    def create(self, text="Ensayar", **fields):
        return self.store.mutate(dict(op="create", task=dict(text=text, **fields)))

    def change(self, row, op="update", **fields):
        return self.store.mutate(dict(op=op, id=row["id"], version=row["version"], task=fields))

    def test_round_trip_all_fields_and_escape(self):
        description = "Café \n<!-- -->\u2028\x85- [x] falsa ^km-abcdefff"
        task = self.create("🎻 Ensayar", description=description, project="Recital", tags=["música"],
                           start="2028-02-05", due="2028-02-29", time="10:15", priority="Urgente",
                           status="En espera", reminder="2028-02-27T10:15", repeat="Nunca",
                           subtasks=[dict(text="Llamar", done=True)])
        self.assertRegex(task["id"], r"^[0-9a-f]{8}$")
        self.assertIsInstance(datetime.fromisoformat(task["created"]), datetime)
        self.assertEqual(task["completed"], "")
        self.assertEqual(task["description"], description)
        self.assertFalse(task["done"])
        data = self.path.read_text(encoding="utf-8")
        self.assertEqual(len(data.splitlines()), 5)
        self.assertIn(f"- [ ] 🎻 Ensayar ^km-{task['id']}\n<!-- km-meta ", data)
        self.assertEqual(data.count("-->"), 2)
        self.assertEqual(TaskStore(Memory(self.vault), _LOCK).list(), [task])
        renamed = self.change(task, text="Practicar", status="En progreso")
        self.assertEqual(renamed["id"], task["id"])
        self.assertNotEqual(renamed["version"], task["version"])
        self.assertEqual(renamed["subtasks"], task["subtasks"])

    def test_archive_restore_duplicate_delete(self):
        source = self.create(subtasks=[dict(text="Reservar", done=True)], status="Completada")
        self.assertTrue(source["done"] and source["completed"])
        archived = self.change(source, "archive")
        self.assertTrue(archived["archived"])
        clone = self.change(archived, "duplicate")
        self.assertNotEqual(clone["id"], source["id"])
        self.assertEqual(clone["text"], source["text"])
        self.assertFalse(clone["archived"] or clone["done"] or clone["subtasks"][0]["done"])
        self.assertEqual(self.store.list(), [clone, archived])
        revived = self.change(archived, "restore")
        self.assertFalse(revived["archived"])
        with self.assertRaises(ValueError):
            self.change(revived, "delete")
        deleted = self.store.mutate(dict(op="delete", id=revived["id"], version=revived["version"], confirm=True))
        self.assertEqual(deleted, revived)
        self.assertEqual(self.store.list(), [clone])
        self.assertNotIn(revived["id"], self.path.read_text(encoding="utf-8"))

    def test_legacy_checkbox_and_unrelated_edits(self):
        prefix = b"<!-- Kowalski v1 -->\r\n# Tareas\r\n\r\n- [ ] Manual\r\n"
        self.path.write_bytes(prefix + b"- [ ] Recoger el pan ^km-deadbeef")
        task, = self.store.list()
        self.assertEqual(task["priority"], "Media")
        self.assertFalse(task["done"])
        self.assertEqual(task["created"], "")
        suffix = b"\r\n\r\nUn apunte independiente sin salto final"
        self.path.write_bytes(self.path.read_bytes() + suffix)
        checked = self.change(task, done=True)
        self.assertEqual(checked["status"], "Completada")
        self.assertTrue(checked["completed"])
        raw = self.path.read_bytes()
        self.assertTrue(raw.startswith(prefix + b"- [x] Recoger el pan ^km-deadbeef\r\n"))
        self.assertTrue(raw.endswith(suffix))
        self.path.write_bytes(raw.replace(b"[x]", b"[ ]").replace(b"Recoger", b"Comprar"))
        updated, = self.store.list()
        self.assertEqual(updated["text"], "Comprar el pan")
        self.assertFalse(updated["done"] or updated["completed"])
        self.assertEqual(updated["status"], "Pendiente")
        with self.assertRaisesRegex(ValueError, "cambi"):
            self.change(checked, text="Cambio atrasado")
        self.assertEqual(self.store.list(), [updated])

    def test_spanish_commands_share_the_same_record(self):
        tell = self.memory.handle
        tell('Crea una tarea reservar sala para 2028-03-04 a las 9:05 en proyecto "Recital" prioridad alta #teatro')
        row, = self.store.list()
        self.assertEqual(row["text"], "reservar sala")
        self.assertEqual((row["due"], row["time"]), ("2028-03-04", "09:05"))
        self.assertEqual((row["project"], row["tags"], row["priority"]), ("Recital", ["teatro"], "Alta"))
        tell("Recuérdame la tarea reservar sala el 2028-03-03 a las 17:00")
        tell("Inicia la tarea reservar sala")
        active, = self.memory.overview()["tasks"]
        self.assertEqual(active["reminder"], "2028-03-03T17:00")
        self.assertEqual(active["status"], "En progreso")
        self.assertEqual(self.change(active, priority="Urgente")["id"], row["id"])
        tell("Archiva la tarea " + row["id"])
        self.assertIn("reservar sala", tell("Tareas archivadas"))
        self.assertNotIn("reservar sala", self.memory.context("sala"))
        tell("Restaura la tarea reservar sala")
        self.assertIn("reservar sala", self.memory.context("sala"))
        tell("Cancela la tarea reservar sala")
        self.assertNotIn("reservar sala", self.memory.context("sala"))

    def test_version_checks_and_metadata_edits(self):
        row = self.create()
        with self.assertRaises(ValueError):
            self.store.mutate(dict(op="update", id=row["id"], task=dict(text="Cambio")))
        self.path.write_bytes(self.path.read_bytes().replace(b'"Media"', b'"Alta"'))
        current, = self.store.list()
        self.assertEqual(current["priority"], "Alta")
        for op in ("update", "delete", "duplicate", "archive", "restore"):
            with self.subTest(op=op), self.assertRaisesRegex(ValueError, "cambi"):
                self.change(row, op)
        self.assertEqual(self.store.list(), [current])

    def test_recurrence_once_and_reminder_offsets(self):
        original = self.create(due="2026-01-31", start="2026-01-29", time="11:45",
                               reminder="2026-01-30T16:00", repeat="Mensual",
                               subtasks=[dict(text="Revisar", done=True)])
        done = self.change(original, status="Completada")
        february, parent = self.store.list()
        self.assertEqual(parent, done)
        self.assertEqual(february["start"], "2026-02-26")
        self.assertEqual(february["due"], "2026-02-28")
        self.assertEqual(february["reminder"], "2026-02-27T16:00")
        self.assertFalse(february["subtasks"][0]["done"])
        reopened = self.change(done, done=False)
        self.change(reopened, done=True)
        self.assertEqual(len(self.store.list()), 2)
        self.change(february, done=True)
        self.assertEqual(self.store.list()[0]["due"], "2026-03-31")

    def test_external_completion_generates_one_instance_even_after_restart(self):
        self.create(start="2026-05-01", repeat="Diaria")
        self.create(reminder="2026-12-31T21:00", repeat="Semanal")
        self.path.write_bytes(self.path.read_bytes().replace(b"[ ]", b"[X]"))
        rows = self.store.list()
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]["reminder"], "2027-01-07T21:00")
        self.assertEqual(rows[1]["start"], "2026-05-02")
        self.assertTrue(rows[2]["done"] and rows[3]["done"])
        self.assertEqual(TaskStore(Memory(self.vault), _LOCK).list(), rows)
        self.assertEqual(self.path.read_text(encoding="utf-8").count("[X]"), 2)

    def test_duplicate_ids_invalid_or_detached_meta_do_not_overwrite(self):
        task = self.create()
        raw = self.path.read_text(encoding="utf-8")
        for bad in (raw + f"- [ ] Repetida ^km-{task['id']}\n", raw.replace("km-meta {", "km-meta !"),
                    raw.replace("<!-- km-meta", "\n<!-- km-meta"), raw.replace('"id":', '"id":"11111111","id":'),
                    raw.replace('"id":', '"otro":'), raw.replace('"Media"', '"Especial"')):
            with self.subTest(case=bad):
                self.path.write_text(bad, encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.store.list()
                with self.assertRaises(ValueError):
                    self.create("Otra")
                self.assertEqual(self.path.read_text(encoding="utf-8"), bad)

    def test_validation_does_not_modify_file(self):
        row = self.create()
        for invalid in ({"text": ""}, {"text": "A\n- [ ] B ^km-1234abcd"}, {"status": "Otra"},
                        {"priority": []}, {"subtasks": [{"text":"A", "done": 0}]}, {"tags": [""]},
                        {"reminder": "2026-02-30T10:00"}, {"start": "2025-01-03", "due": "2025-01-01"},
                        {"time": "5:30"}, {"repeat": "Anual"}, {"id": "abc"}, {"due": False},
                        {"done": 1}, {"done": True, "status": "Cancelada"}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.change(row, **invalid)
        self.assertEqual(self.store.list(), [row])

    def test_concurrent_creates_preserve_all_and_collision_retries(self):
        with patch("tasks.secrets.token_hex", side_effect=["11111111", "11111111", "22222222"]):
            self.create()
            self.create()
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: TaskStore(Memory(self.vault), _LOCK).mutate(
                {"op": "create", "task": {"text": "Igual"}}), range(12)))
        self.assertEqual(len({task["id"] for task in self.store.list()}), 14)

    def test_concurrent_obsidian_writes_and_io_errors(self):
        row = self.create()
        real_write = self.memory._write

        def obsidian_writes(name, before, after):
            self.path.write_text(before + "Edición manual\n", encoding="utf-8")
            real_write(name, before, after)

        with patch.object(self.memory, "_write", side_effect=obsidian_writes):
            with self.assertRaisesRegex(ValueError, "cambi"):
                self.change(row, text="No debe guardarse")
        self.assertTrue(self.path.read_text(encoding="utf-8").endswith("Edición manual\n"))
        with patch("memory.Path.replace", side_effect=OSError("Disco lleno")):
            with self.assertRaisesRegex(OSError, "Disco lleno"):
                self.change(row, done=True)
        self.assertEqual(self.store.list(), [row])
        self.assertEqual(list(self.memory.root.iterdir()), [self.path])


if __name__ == "__main__":
    unittest.main()
