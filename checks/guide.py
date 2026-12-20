"""Comprueba los ejemplos, la búsqueda y la protección de borradores en Chromium."""
from pathlib import Path
import shutil
import sys
import tempfile
import threading
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mark


def check_phrases(rows):
    """Verifica las etiquetas de la guía sin enviar datos a un modelo ni abrir aplicaciones."""
    with tempfile.TemporaryDirectory() as tmp, patch("brain._catalog", return_value=[]), \
            patch("actions.execute", side_effect=AssertionError("Acción sin permiso")):
        assistant = mark.Mark(Path(tmp))
        for name in ("foto.jpg", "video.mp4"):
            (assistant.work / name).touch()
        for row in rows:
            response = assistant.chat({"text": row["phrase"]})
            assert bool(response.get("unavailable")) == (row["topic"] == "ai"), row["phrase"]
            assert bool(response.get("confirm")) == ("Tú confirmas" in row["note"]), row["phrase"]
            if "confirm" in response:
                assistant.decide({"id": response["confirm"], "approve": False})
            if response.get("operation") == "create":
                (assistant.work / "ideas.txt").write_text("Un ejemplo", encoding="utf-8")


def run(page, server):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(8000)
    page.goto(f"http://{server.host}/#{server.token}")
    page.wait_for_function("()=>typeof view !== 'undefined' && view === 'chat'")
    page.click("aside [data-view=help]")
    el = page.locator
    cards = el(".guide-example")
    search = el(".guide-search input")
    expect(cards).to_have_count(6)
    page.click(".guide [data-toggle]")
    assert cards.count() >= 40
    page.click(".guide [data-toggle]")
    expect(cards).to_have_count(6)
    for theme in ("dark", "light"):
        page.evaluate("theme=>document.documentElement.dataset.theme=theme", theme)
        for width in (1440, 768, 390, 320):
            page.set_viewport_size({"width": width, "height": 800})
            assert el("#panel").evaluate("e=>e.scrollWidth<=e.clientWidth+1"), width
    page.set_viewport_size({"width": 1280, "height": 920})
    search.fill("como poner musica")
    expect(cards.first).to_contain_text("YouTube")
    expect(cards.first).to_contain_text("Tú confirmas")
    search.fill("recordatorios")
    expect(el(".guide-list")).to_contain_text("tomar agua")
    search.fill("<img src=x>")
    expect(el(".guide-empty")).to_be_visible()
    expect(el(".guide img")).to_have_count(0)
    page.click(".guide [data-reset]")
    expect(search).to_be_focused()
    page.click("[data-topic=ai]")
    expect(cards.first).to_contain_text("Necesita IA")
    page.click('[data-topic=""]')
    search.fill("WhatsApp")
    expect(cards).to_have_count(1)
    cards.first.press("Enter")
    expect(el("#text")).to_have_value("Abre WhatsApp Web")
    expect(el("#messages .msg")).to_have_count(0)
    page.click("aside [data-view=help]")
    cards.first.click()
    page.click("#modal button:first-child")
    expect(el("#text")).to_have_value("Abre WhatsApp Web")
    cards.first.click()
    page.click("#modal button.primary")
    expect(el("#text")).to_have_value("Anota como tarea llamar a mamá mañana")
    expect(el("#text")).to_be_focused()
    assert not server.mark.state()["tasks"]
    page.click("#send")
    expect(el("#messages .msg")).to_have_count(2)
    assert server.mark.state()["tasks"][0]["text"] == "llamar a mamá"
    page.click("aside [data-view=help]")
    page.click("[data-topic=notes]")
    page.click(".guide-bar [data-view=memory]")
    expect(el("#memory-map")).to_be_visible()
    page.click("aside [data-view=help]")
    page.click("[data-topic=files]")
    page.click(".guide-bar [data-view=settings]")
    expect(el("#folder")).to_be_visible()
    expect(el("#locations summary")).to_be_focused()
    page.click("aside [data-view=team]")
    page.click("#agents [data-view=settings]")
    expect(el("#catalog")).to_be_visible()
    expect(el("#tech summary")).to_be_focused()
    check_phrases(page.evaluate("() => Guide.entries()"))
    assert not errors, errors


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as home, mark.create_server(Path(home), 0) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        try:
            run(browser.new_page(reduced_motion="reduce"), server)
            print("Guía de ejemplos verificada en Chromium")
        finally:
            browser.close()
            server.shutdown()
