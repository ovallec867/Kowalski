"""Búsqueda local en Chromium, sin Ollama ni servicios externos."""
from pathlib import Path
import shutil
import sys
import tempfile
import threading

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mark


def run(page, server):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(8000)
    server.mark.chat({"text": "Recuerda que mi pájaro se llama <img src=x>"})
    server.mark.chat({"text": "Tarea: Preparar la reunión del miércoles"})
    page.goto(f"http://{server.host}/#{server.token}")
    page.wait_for_function("()=>typeof system !== 'undefined' && system && typeof QuickFind !== 'undefined'")
    el = page.locator
    box = el("#find-box")
    field = el("#find-box input")
    page.click("#quick-find")
    expect(field).to_be_focused()
    expect(box.locator("img")).to_have_count(0)
    page.keyboard.press("ArrowDown")
    expect(field).to_have_attribute("aria-activedescendant", "find-item-1")
    field.fill("palabra-desconocida")
    expect(box).to_contain_text("Sin coincidencias")
    page.keyboard.press("Escape")
    expect(box).to_have_count(0)
    page.keyboard.press("Control+k")
    field.fill("miercoles")
    page.keyboard.press("Enter")
    expect(el(".task-details")).to_contain_text("Preparar la reunión")
    page.click(".te-close")
    page.keyboard.press("Meta+k")
    field.fill("pajaro")
    box.locator('[role="option"]').click()
    expect(el(".find-match")).to_contain_text("<img src=x>")
    page.click("#new")
    page.fill("#text", "20 + 22")
    page.click("#send")
    expect(el("#messages")).to_contain_text("42")
    page.click("#new")
    page.fill("#text", "Conservar borrador")
    page.keyboard.press("Control+k")
    field.fill("42")
    page.keyboard.press("Enter")
    page.click("#modal button:first-child")
    expect(el("#text")).to_have_value("Conservar borrador")
    page.keyboard.press("Control+k")
    field.fill("42")
    page.keyboard.press("Enter")
    page.click("#modal .primary")
    expect(el("#messages .find-match")).to_contain_text("42")
    page.set_viewport_size({"width": 320, "height": 680})
    page.click("#expand")
    page.click("#quick-find")
    expect(field).to_be_focused()
    assert box.evaluate("d=>d.scrollWidth<=d.clientWidth+1")
    field.fill("ajustes")
    page.keyboard.press("Enter")
    expect(el("#dark")).to_be_visible()
    for query, group in [("microfono", "dictation"), ("boveda", "locations"), ("modelos", "tech")]:
        page.keyboard.press("Control+k")
        field.fill(query)
        page.keyboard.press("Enter")
        expect(el(f"#{group}[open] summary")).to_be_focused()
    page.keyboard.press("Control+k")
    field.fill("WhatsApp")
    page.keyboard.press("Enter")
    expect(el(".guide-list")).to_contain_text("WhatsApp")
    page.keyboard.press("Control+k")
    field.fill("crear una tarea")
    page.keyboard.press("Enter")
    expect(el("dialog[open]")).to_contain_text("Crear una tarea")
    page.keyboard.press("Escape")
    assert not errors, errors


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as home, sync_playwright() as pw:
        server = mark.create_server(Path(home), 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        try:
            run(browser.new_page(), server)
            print("Búsqueda local verificada en Chromium")
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
