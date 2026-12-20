"""Prueba el primer uso sin cuentas, modelos, audio real ni permisos del sistema."""
from pathlib import Path
import shutil
import sys
import tempfile
import threading
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mark


def run(page, server):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(15000)
    page.add_init_script("""window.SpeechRecognition = class {
        start(){this.onresult({results:[[{transcript:'Preparar presentación de ventas'}]]})}
        stop(){this.onend()}
    }""")
    page.goto(f"http://{server.host}/#{server.token}")
    el = page.locator
    expect(el("#model-text")).to_have_text("Modo básico")
    for width, height in [(1366, 800), (768, 940), (390, 844), (320, 630)]:
        page.set_viewport_size({"width":width, "height":height})
        assert el("#welcome").evaluate("e => e.scrollWidth<=e.clientWidth+1"), width
        expect(el("#suggestions button")).to_have_count(4)

    page.click("#intro-link")
    expect(el('.starter input[value="simple"]')).to_be_checked()
    page.fill('.starter [name=name]', "Lucía <b>texto</b>")
    page.click(".starter button.primary")
    page.click("[data-pick=note]")
    expect(el(".starter [name=text]")).to_have_value("")
    page.click(".starter-dictate")
    expect(el("#modal")).to_contain_text("Dictado del navegador")
    page.click("#dialog .primary")
    expect(el(".starter [name=text]")).to_have_value("Preparar presentación de ventas")
    expect(el("#text")).to_have_value("")
    assert not server.mark.state()["notes"]
    page.click(".starter button[type=submit]")
    page.click(".starter [data-go]")
    expect(el(".item").first).to_contain_text("Preparar presentación")
    page.click("button[data-section=locations]")
    expect(el("#vault")).to_be_visible()
    page.reload()
    expect(el(".hero h1")).to_contain_text("Lucía <b>texto</b>")
    expect(el(".hero h1 b")).to_have_count(0)
    expect(el("#intro-link")).to_be_hidden()
    page.set_viewport_size({"width": 1280, "height": 900})
    expect(el('aside [data-view="team"]')).to_be_hidden()
    page.click("#more-nav")
    expect(el('aside [data-view="team"]')).to_be_visible()
    page.click('#suggestions [data-launch="task"]')
    page.fill('.starter [name=text]', "Enviar presupuesto")
    page.click(".starter button[type=submit]")
    page.click(".starter [data-done]")
    expect(el("#today-preview")).to_contain_text("Enviar presupuesto")
    page.click("#today-preview button")
    expect(el(".task-details")).to_contain_text("Enviar presupuesto")
    page.click(".te-close")
    page.click("aside [data-view=chat]")

    page.click('#suggestions [data-launch="reminder"]')
    page.fill('.starter [name=text]', "Revisar el calendario")
    page.click('.starter [data-date=next]')
    page.fill('.starter [name=time]', '08:15')
    page.click(".starter button[type=submit]")
    page.click(".starter [data-go]")
    expect(el(".task-details")).to_contain_text("Revisar el calendario")
    page.click(".te-close")
    assert any(t["reminder"].endswith("T08:15") for t in server.mark.state()["tasks"])
    page.click("#new")
    page.fill("#text", "Recuérdame mañana a las nueve llamar a Elena")
    page.click("#send")
    expect(el(".msg").last).to_contain_text("09:00")
    page.click("[data-receipt]")
    expect(el(".task-details")).to_contain_text("llamar a Elena")
    page.click(".te-close")
    page.click("#new")
    page.fill("#text", "Mis recordatorios")
    page.click("#send")
    expect(el(".msg").last).to_contain_text("08:15")
    expect(el(".msg").last).to_contain_text("09:00")

    page.click("#new")
    page.click('#suggestions [data-launch="youtube"]')
    expect(el("[data-yes]")).to_have_text("Abrir")
    page.click("[data-no]")
    expect(el(".msg").last).to_contain_text("cancelada")
    page.fill("#text", "Escribe una canción sobre el mar")
    page.click("#send")
    expect(el(".msg").last).to_contain_text("modo básico")
    el('#messages [data-launch=ai]').last.click()
    expect(el(".starter")).to_contain_text("Descarga Ollama")
    page.click(".starter [data-advanced]")
    expect(el("#models")).to_be_visible()
    page.click('.pref-main [data-launch="intro"]')
    page.check('.starter input[value="all"]')
    page.click(".starter button.primary")
    page.click(".starter [data-done]")
    expect(el("#more-nav")).to_be_hidden()
    expect(el("aside [data-view=team]")).to_be_visible()
    assert not errors, errors


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as home, sync_playwright() as pw, \
            patch("brain._catalog", side_effect=mark.brain._OllamaError("Sin modelo")), \
            patch("voice.available", return_value=False):
        server = mark.create_server(Path(home), 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        try:
            run(browser.new_page(locale="es-CO", color_scheme="dark", reduced_motion="reduce"), server)
            print("Inicio, dictado simulado, recordatorios y asistencia básica verificados en Chromium")
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
