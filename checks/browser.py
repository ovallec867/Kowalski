"""Prueba opcional en Chromium. Requiere Playwright y un navegador Chromium."""
from datetime import date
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
    page.set_default_timeout(12000)
    page.goto(f"http://{server.host}/#{server.token}")
    el = page.locator
    page.click("aside [data-view=tasks]")
    expect(el("#task-results")).to_be_visible()
    page.click(".quick-add")
    page.fill(".task-editor input[name=text]", "Revisar informe")
    page.click(".te-expand")
    page.fill(".task-editor input[name=project]", "Estudio")
    page.fill(".task-editor input[name=due]", date.today().isoformat())
    page.select_option(".task-editor select[name=priority]", "Alta")
    page.fill(".task-editor input[name=tags]", "cierre, mayo")
    page.fill(".task-editor input[name=newSubtask]", "Verificar cifras")
    page.click(".task-editor [type=submit]")
    expect(el(".task-name")).to_contain_text("Revisar informe")
    page.click(".task-name")
    page.check("[data-sub-index]")
    expect(el(".task-dialog .te-count")).to_have_text("1 de 1")
    page.click(".te-close")
    page.click("[data-mode=Kanban]")
    source = el("[data-drag]")
    source.drag_to(el('[data-column="En progreso"]'))
    expect(el('[data-column="En progreso"] [data-drag]')).to_have_count(1)
    assert server.mark.state()["tasks"][0]["status"] == "En progreso"
    page.click("[data-mode=Calendario]")
    expect(el(".current .calendar-task")).to_have_count(1)
    for value in ["Semanal", "Diario", "Mensual"]:
        page.select_option("[data-filter=calendar]", value)
        expect(el(".current")).to_contain_text("Revisar informe")
    page.click("[data-mode=Tabla]")
    expect(el("tbody")).to_contain_text("En progreso")
    page.fill("#task-search", "texto inexistente")
    expect(el("#result-count")).to_have_text("0 tareas")
    page.click("[data-reset]")
    page.select_option("[data-filter=priority]", "Alta")
    page.click("[data-mode=Lista]")
    page.click(".task-edit")
    path = server.mark.memory.root / "Tareas.md"
    path.write_text(path.read_text("utf8").replace("Revisar informe", "Editado en Obsidian"), "utf8")
    page.fill(".task-editor input[name=text]", "Borrador desactualizado")
    page.click(".task-editor [type=submit]")
    expect(el(".te-message")).to_contain_text("cambió")
    page.click(".te-cancel")
    expect(el(".task-name")).to_contain_text("Editado en Obsidian")
    path.write_text(path.read_text("utf8").replace("[ ]", "[x]"), "utf8")
    expect(el(".task-line .status-3")).to_be_visible(timeout=12000)
    expect(el(".weekly b")).to_have_text("100%")
    page.click(".task-name")
    page.click("[data-op=duplicate]")
    expect(el(".task-name")).to_have_count(2)
    el(".task-name").first.click()
    page.click("[data-op=archive]")
    expect(el(".task-name")).to_have_count(1)
    page.click('.task-folders [data-folder="6"]')
    page.click(".task-name")
    page.click("[data-op=restore]")
    expect(el(".task-name")).to_have_count(0)
    page.click('.task-folders [data-folder="4"]')
    el(".task-name").first.click()
    page.click("[data-op=delete]")
    page.click("#modal .primary")
    expect(el(".task-name")).to_have_count(1)
    page.click("#new")
    page.fill("#text", "Tarea: Preparar contrato para mañana a las 09:00 prioridad alta #clientes")
    page.click("#send")
    expect(el("#messages .msg").last).to_contain_text("Tarea pendiente")
    page.fill("#text", "Recuérdame la tarea Preparar contrato hoy a las 00:00")
    page.click("#send")
    expect(el(".task-notice")).to_contain_text("Preparar contrato")
    page.click(".task-notice [title=Descartar]")
    page.click("aside [data-view=settings]")
    page.check("#dark")
    page.click("aside [data-view=tasks]")
    for width in [1440, 1024, 768, 390, 320]:
        page.set_viewport_size({"width": width, "height": 810})
        for mode in ["Lista", "Tabla", "Kanban", "Calendario"]:
            page.click(f"[data-mode={mode}]")
            assert page.evaluate("document.querySelector('#panel').scrollWidth <= document.querySelector('#panel').clientWidth+1"), (width, mode)
    page.reload()
    expect(el("html")).to_have_attribute("data-theme", "dark")
    assert not errors, errors


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as home, sync_playwright() as pw:
        server = mark.create_server(Path(home), 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        try:
            run(browser.new_page(viewport={"width": 1440, "height": 960}), server)
            print("Flujo de tareas verificado en Chromium")
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
