from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from timers import Timers


class TimerTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name).resolve() / "privado" / "timers.json"
        self.timers = Timers(self.path)

    @patch("timers.time.time", return_value=1700000000.25)
    def test_duration_persist_and_expire(self, clock):
        self.assertEqual(self.timers.list(), [])
        self.timers.handle("Pon un temporizador de 25 minutos para descansar")
        self.timers.handle("Temporizador 5 segundos")
        restored = Timers(self.path)
        short, long = restored.list()
        self.assertEqual(short["label"], "5 segundos")
        self.assertEqual(short["end"], 1700000005.25)
        self.assertEqual(long["label"], "descansar")
        self.assertEqual(long["end"], 1700001500.25)
        self.assertIn("00:25:00", restored.handle("Mis temporizadores"))
        clock.return_value += 5
        self.assertIn("Terminado", restored.handle("Mis temporizadores"))
        self.assertEqual(len(restored.list()), 2)
        restored.handle("Cancela temporizador " + short["id"])
        self.assertEqual(self.timers.list(), [long])
        self.timers.handle("Cancela el temporizador descansar")
        self.assertEqual(restored.list(), [])

    @patch("timers.time.time", return_value=10)
    def test_spanish_commands(self, _clock):
        self.timers.handle("Recuérdame en una hora llamar al médico.")
        self.timers.handle("Avísame dentro de media hora para pasear al perro")
        self.timers.handle("Ponme un temporizador de 1 h y 15 minutos: Reunión")
        self.timers.handle("Temporizador 30s")
        self.timers.handle("Recuérdame en una hora y media ir al banco")
        self.timers.handle("Programa un temporizador por cinco minutos")
        self.assertEqual([(row["end"], row["label"]) for row in self.timers.list()], [
            (40, "30s"), (310, "cinco minutos"), (1810, "pasear al perro"),
            (3610, "llamar al médico"), (4510, "Reunión"), (5410, "ir al banco")])

    def test_unrecognized_and_invalid(self):
        self.assertIsNone(self.timers.handle("¿Qué recuerdas?"))
        for bad in ("0 minutos", "-1 hora", "5", "3000 días", "5 segundos " + "a"*161):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.timers.handle("Temporizador " + bad)
        self.assertFalse(self.path.exists())

    def test_concurrent_and_ambiguous_cancel(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: Timers(self.path).handle("Temporizador 1 min para agua"),
                          range(12)))
        self.assertIn("identificador", self.timers.handle("Cancela temporizador agua"))
        self.assertIn("identificador", self.timers.handle("Detén el temporizador"))
        self.assertIn("No encontré", self.timers.handle("Cancela temporizador 123"))
        self.assertEqual(len({r["id"] for r in self.timers.list()}), 12)

    def test_invalid_existing_data_and_interrupted_write(self):
        self.path.parent.mkdir()
        for data in ("oops", "{}", "[{}]", '[{"id":"abcd1234","label":"uno","end":NaN}]'):
            self.path.write_text(data, encoding="utf-8")
            with self.assertRaises(ValueError):
                self.timers.handle("Temporizador 5 segundos")
            self.assertEqual(self.path.read_text(encoding="utf-8"), data)
        self.path.write_text("[]", encoding="utf-8")
        with patch("timers.Path.replace", side_effect=OSError("fallo")):
            with self.assertRaises(OSError):
                self.timers.handle("Temporizador 5 segundos")
        self.assertEqual(self.timers.list(), [])
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_symlink_rejected(self):
        self.path.parent.mkdir()
        try:
            self.path.symlink_to(self.path.parent / "otro.json")
        except OSError as error:
            self.skipTest(str(error))
        with self.assertRaises(ValueError):
            self.timers.handle("Temporizador 5 segundos")


if __name__ == "__main__":
    unittest.main()
