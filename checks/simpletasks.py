"""Verifica la lista diaria opcional y el cambio de vista en Chromium."""
from datetime import date, timedelta
from pathlib import Path
import shutil
import sys
import tempfile
import threading

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mark


def run(page, server):
    today = date.today()
    yesterday = (today - timedelta(days=1)).isoformat()
    tomorrow = (today + timedelta(days=1)).isoformat()
    for task in (
        dict(text="Enviar la propuesta", due=today.isoformat(), priority="Urgente", status="En progreso"),
        dict(text="Llamar a contabilidad", due=yesterday),
        dict(text="Preparar la reunión", due=tomorrow, time="14:00"),
        dict(text="Revisar las fotos", start=yesterday),
        dict(text="Anotar ideas"),
        dict(text="Reunión cancelada", status="Cancelada"),
    ):
        server.mark.dispatch("/api/tasks", {"op": "create", "task": task})

    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(12000)
    page.goto(f"http://{server.host}/#{server.token}")
    page.wait_for_function("()=>typeof view !== 'undefined' && view === 'chat'")
    el = page.locator
    page.click("#intro-link")
    page.check('input[name="layout"][value="simple"]')
    page.click(".starter button.primary")
    page.click(".starter [data-done]")
    page.click("aside [data-view=tasks]")
    groups = el(".day-section")
    expect(groups).to_have_count(4)
    for i, label in enumerate(("Enviar", "contabilidad", "Preparar", "Revisar")):
        expect(groups.nth(i)).to_contain_text(label)
    expect(groups.last).to_contain_text("Anotar")
    expect(el(".task-day .task-line")).to_have_count(5)
    expect(el(".task-day .metrics")).to_have_count(0)
    expect(el(".task-timers")).to_be_visible()
    expect(el("[data-alerts]")).to_be_visible()
    for theme in ("dark", "light"):
        page.evaluate("theme => document.documentElement.dataset.theme=theme", theme)
        for width in (1366, 768, 390, 320):
            page.set_viewport_size({"width": width, "height": 840})
            assert el("#panel").evaluate("e=>e.scrollWidth<=e.clientWidth+1"), width
    groups.first.locator(".task-name").click()
    expect(el(".task-details")).to_contain_text("Enviar la propuesta")
    page.click(".te-close")
    groups.first.locator(".task-edit").click()
    page.fill(".task-editor input[name=text]", "Enviar el resumen")
    page.click(".task-editor [type=submit]")
    expect(groups.first).to_contain_text("Enviar el resumen")
    groups.first.locator("[data-toggle]").click()
    expect(groups.first).to_contain_text("No tienes tareas")
    page.get_by_role("button", name="Deshacer").click()
    expect(groups.first).to_contain_text("Enviar el resumen")
    assert next(t for t in server.mark.state()["tasks"] if t["text"] == "Enviar el resumen")["status"] == "En progreso"
    groups.first.locator("[data-toggle]").click()
    page.click(".day-done summary")
    expect(el(".day-done")).to_contain_text("Enviar el resumen")
    el(".day-done [data-toggle]").click()
    expect(groups.first).to_contain_text("Enviar el resumen")
    expect(el(".day-done")).to_have_count(0)
    groups.first.locator("[data-toggle]").click()
    expect(groups.first).to_contain_text("No tienes tareas")
    page.click("[data-task-layout=full]")
    expect(el(".metrics")).to_be_visible()
    expect(el(".task-line .done")).to_have_text("Enviar el resumen")
    page.set_viewport_size({"width": 1366, "height": 840})
    page.click("aside [data-view=memory]")
    page.click("aside [data-view=tasks]")
    page.click("[data-task-layout=simple]")
    page.click(".task-day [data-launch=task]")
    page.fill(".starter [name=text]", "Una tarea de hoy")
    page.click(".starter [type=submit]")
    page.click(".starter [data-done]")
    expect(groups.first).to_contain_text("Una tarea de hoy")
    groups.first.locator("[data-toggle]").click()
    expect(el("#toast button")).to_have_text("Deshacer")
    saved = next(t for t in server.mark.state()["tasks"] if t["text"] == "Una tarea de hoy")
    server.mark.dispatch("/api/tasks", {"op": "update", "version": saved["version"], "id": saved["id"],
                                        "task": {"text": "Cambio desde la bóveda"}})
    page.click("#toast button")
    expect(el("#toast")).to_contain_text("La tarea cambió")
    item = next(t for t in server.mark.state()["tasks"] if t["id"] == saved["id"])
    assert item["text"] == "Cambio desde la bóveda" and item["done"]
    assert not errors, errors


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, mark.create_server(Path(tmp), 0) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        try:
            run(browser.new_page(reduced_motion="reduce"), server)
            print("Vista diaria verificada en Chromium")
        finally:
            browser.close()
            server.shutdown()
