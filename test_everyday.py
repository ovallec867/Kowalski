"""Frases de uso diario pasadas por el mismo chat que usan el texto y el dictado."""
from datetime import date, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from everyday import alerts, normalize, reminder
from mark import Mark


class EverydayTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.app = Mark(self.home)
        self.tomorrow = (date.today() + timedelta(days=1)).isoformat()

    def chat(self, phrase):
        with patch.object(self.app.catalog, "answer", side_effect=AssertionError("Se llamó al modelo")):
            return self.app.chat({"text": phrase})

    def test_date_with_polite_speech_creates_persistent_reminder(self):
        response = self.chat("Mark, por favor, ¿me puedes recordar que mañana tengo que llamar a mamá a las 9?")
        task, = Mark(self.home).state()["tasks"]
        self.assertEqual(response["receipt"], {"kind": "task", "id": task["id"], "created": True})
        self.assertEqual(task["text"], "llamar a mamá")
        self.assertEqual(task["due"], self.tomorrow)
        self.assertEqual(task["time"], "09:00")
        self.assertEqual(task["reminder"], self.tomorrow + "T09:00")
        self.assertFalse(self.app.state()["timers"])

    def test_clock_variants(self):
        for text, expected in [
            ("Avísame mañana a las nueve llamar al taller", "09:00"),
            ("Avísame mañana a las nueve y media que tengo que llamar al taller", "09:30"),
            ("Avísame mañana a las doce y cuarto de la noche llamar al taller", "00:15"),
            ("Avísame mañana a las nueve por la noche llamar al taller", "21:00"),
            ("Avísame mañana a las nueve por la mañana llamar al taller", "09:00"),
            ("Avísame mañana a las seis de tarde llamar al taller", "18:00"),
            ("Recuérdame llamar al taller mañana a las 6:45 pm.", "18:45"),
            ("Recuérdame a la una de la tarde llamar al taller mañana", "13:00"),
            ("¿Podrías recordarme mañana a las doce del día llamar al taller?", "12:00"),
            ("Recuérdame llamar al taller mañana a las 12 a.m.", "00:00"),
            ("Recuérdame mañana llamar al taller a las 21:30", "21:30"),
        ]:
            with self.subTest(text=text):
                self.assertEqual(reminder(normalize(text)), {"text": "llamar al taller", "due": self.tomorrow,
                                                              "time": expected, "reminder": self.tomorrow+"T"+expected})

    def test_missing_past_or_invalid_time_does_not_create_task(self):
        for text in ("Recuérdame mañana comprar leche", "Recuérdame mañana a las 9",
                     "Recuérdame mañana a las nueve por la noche",
                     "Recuérdame mañana a las 25 comprar leche", "Avísame mañana a las 2:75 llamar",
                     "Recuérdame mañana a las 20pm comprar leche",
                     "Avísame 2001-02-01 a las 12 comprar leche", "Recuérdame mañana a las 9 o las 11 llamar"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.chat(text)
        self.assertFalse(self.app.state()["tasks"])

    def test_existing_task_and_relative_timers_are_not_duplicated(self):
        self.chat("Anota como tarea comprar leche mañana")
        self.chat("Recuérdame la tarea comprar leche mañana a las 15:00")
        self.chat("¿Puedes recordarme en media hora medir la temperatura?")
        self.chat("Ponme un temporizador de 10 minutos")
        task, = self.app.state()["tasks"]
        self.assertEqual(task["text"], "comprar leche")
        self.assertEqual(task["reminder"], self.tomorrow+"T15:00")
        self.assertEqual(len(self.app.state()["timers"]), 2)
        self.assertEqual(normalize("Recuérdame la tarea comprar leche mañana a las 3 pm"),
                         "Recuérdame la tarea comprar leche mañana a las 15:00")

    def test_short_questions_and_notes(self):
        self.chat("Anota que mi color favorito es azul")
        self.assertEqual(self.app.state()["notes"][0]["text"], "mi color favorito es azul")
        self.assertIn("azul", self.chat("¿Podrías mostrarme mis recuerdos?")["reply"])
        self.chat("Por favor, agrega una tarea llamar al banco hoy")
        self.chat("¿Puedes crear una tarea comprar fruta mañana a las ocho de la noche?")
        self.assertIn("banco", self.chat("¿Qué tengo para hoy?")["reply"])
        self.assertNotIn("fruta", self.chat("¿Qué tengo para hoy?")["reply"])
        self.assertIn("20:00", self.chat("¿Qué tengo pendiente mañana?")["reply"])

    def test_polite_open_still_requires_confirmation(self):
        with patch("actions.execute") as execute:
            result = self.chat("Me puedes abrir YouTube por favor")
            self.assertIn("https://www.youtube.com/", result["reply"])
            self.app.decide({"id": result["confirm"], "approve": False})
            execute.assert_not_called()

    def test_do_not_promote_negations_questions_or_unrelated_actions(self):
        examples = [
            "No me puedes abrir YouTube", "Quizás podrías guardar una nota sobre Madrid",
            "Me puedes abrir YouTube o mejor no", "¿Cómo puedo añadir una tarea?",
            "¿Puedes recordar qué pasó ayer?", "¿Podrías explicarme cómo anotar una tarea?",
            "¿Podrías eliminar la tarea del banco?", "¿Me podrías crear el archivo idea.txt con Hola?",
            "Necesito comprar leche mañana", "¿Puedes guardar una nota, tal vez mañana?",
            "¿Me puedes abrir YouTube y hacer una búsqueda?", "¿Puedes abrir el archivo notas.md en vscode?",
            "¿Podrías anotar que hola?\nAlgo más", "Te quiero contar algo", "¿Te acuerdas de la cita?",
        ]
        with patch.object(self.app.catalog, "answer", return_value={"reply": "texto"}):
            for text in examples:
                with self.subTest(text=text):
                    self.assertEqual(self.app.chat({"text": text}), {"reply": "texto"})
        self.assertFalse(self.app.pending)
        self.assertFalse(self.app.state()["notes"])
        self.assertFalse(self.app.state()["tasks"])
        self.assertFalse(self.app.state()["timers"])

    def test_prompts_ask_before_saving(self):
        for phrase, target in [("Quiero guardar una idea", "note"), ("Crear una tarea", "task"),
                               ("¿Puedes programar un recordatorio?", "reminder")]:
            self.assertEqual(self.chat(phrase)["receipt"], {"kind": "form", "form": target})
        self.assertFalse(self.app.state()["tasks"])
        self.assertFalse(self.app.state()["notes"])

    def test_reminder_summary_includes_both_types(self):
        self.chat("Pon un temporizador de 25 minutos para estudiar")
        self.chat("Recuérdame mañana a las nueve visitar a Juan")
        reply = self.chat("Mis recordatorios")["reply"]
        self.assertIn("estudiar", reply)
        self.assertIn("visitar a Juan", reply)
        self.chat("Completa tarea visitar a Juan")
        self.assertNotIn("visitar a Juan", self.chat("Mis recordatorios")["reply"])

    def test_expired_alerts_do_not_hide_future_reminders(self):
        expired = dict(reminder="2000-01-01T08:00", archived=False, done=False, status="Pendiente", text="Aviso pasado")
        future = dict(expired, reminder=self.tomorrow + "T09:00", text="Visitar a Juan")
        reply = alerts([expired] * 30 + [future], [{"end": 1, "label": "Pausa pasada"}])
        self.assertIn("Visitar a Juan", reply)
        self.assertNotIn("Aviso pasado", reply)
        self.assertNotIn("Pausa pasada", reply)

    def test_local_receipts_and_stale_vault(self):
        saved = self.chat("Recuerda que me gusta leer")
        self.assertEqual(saved["receipt"]["id"], self.app.state()["notes"][0]["id"])
        with self.assertRaisesRegex(ValueError, "carpeta"):
            self.app.dispatch("/api/organize", {"text":"Recuerda que prueba", "vault":"otra"})
        self.assertEqual(len(self.app.state()["notes"]), 1)
        self.assertEqual(self.chat("Hola")["receipt"]["kind"], "help")

    def test_basic_and_local_status(self):
        with patch("brain._catalog", return_value=[]):
            self.assertEqual(self.app.dispatch("/api/system", {})["mode"], "basic")
        with patch("brain._catalog", return_value=["qwen3:4b"]):
            self.assertEqual(self.app.dispatch("/api/system", {})["mode"], "local")
