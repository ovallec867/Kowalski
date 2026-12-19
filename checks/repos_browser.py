"""Recorrido local en Chromium con Playwright. KOWALSKI_TEST_DOCKER=1 prueba también el formulario."""
import io
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading
from unittest.mock import patch
import zipfile

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mark


def download(url):
    # Solo se reemplaza la descarga de GitHub. Los ZIP pasan por la revisión habitual.
    projects = {
        "audio": {
            "README.md": "Music, MIDI, podcast",
            "docs/index.html": '<h1>Audio</h1><script type="module" src="./demo.js"></script>',
            "docs/demo.js": "document.querySelector('h1').textContent='Audio listo'",
        },
        "blocked": {".env": "EXAMPLE=false"},
        "guide": {
            "README.md": "# Manual\n<h1>Ejemplo en texto</h1>",
            "ejemplo.py": 'def saludar(nombre: str):\n    return "Hola " + nombre\n',
        },
    }
    project = url.removeprefix("https://github.com/prueba/")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for path, body in projects[project].items():
            archive.writestr(f"{project}-main/{path}", body)
    return buf.getvalue()


def check_width(page, selector):
    for width in (390, 320):
        page.set_viewport_size({"width": width, "height": 800})
        assert page.locator(selector).evaluate("e=>e.scrollWidth<=e.clientWidth+1"), (selector, width)
    page.set_viewport_size({"width": 1280, "height": 900})


def run(page, server, docker):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(12000)
    page.goto(f"http://{server.host}/#{server.token}")
    el = page.locator
    expect(el("#model-text")).not_to_have_text("Local")
    page.fill("#text", "https://github.com/prueba/audio")
    page.click("#send")
    expect(el("#repo-report")).to_contain_text("Revisado")
    check_width(page, "#panel")
    page.click("[data-create]")
    page.fill(".cat-dialog [name=name]", "Aria")
    page.click(".cat-dialog [type=submit]")
    expect(el("#repo-agent option:checked")).to_have_text("Aria")
    page.click("[data-assign]")
    page.click("#dialog .primary")
    expect(el("#repo-report [data-preview]")).to_be_visible()
    page.click("aside [data-view=team]")
    page.get_by_role("button", name="Repositorios de Aria").click()
    expect(el("#repo-filter option:checked")).to_have_text("Aria")
    expect(el("#repo-list")).to_contain_text("prueba/audio")

    page.fill("#repo-url", "https://github.com/prueba/blocked")
    page.click("#repo-form button")
    expect(el("#repo-report")).to_contain_text("Bloqueado")
    expect(el("#repo-report [data-assign]")).to_have_count(0)
    page.fill("#repo-url", "https://github.com/prueba/guide")
    page.click("#repo-form button")
    expect(el("#repo-report")).to_contain_text("Revisado")
    page.select_option("#repo-agent", "ada")
    page.click("[data-assign]")
    page.click("#dialog .primary")
    expect(el("#repo-report [data-preview]")).to_have_text("Abrir explorador")

    page.reload()
    expect(el("#model-text")).not_to_have_text("Local")
    page.click("aside [data-view=repositories]")
    expect(el("[data-discard]")).to_have_count(3)
    for name in ("audio", "guide"):
        with page.expect_popup() as info:
            el(".repo-item").filter(has_text="prueba/" + name).locator("[data-preview]").click()
        popup = info.value
        popup.on("pageerror", lambda error: errors.append(str(error)))
        popup.wait_for_url("http://127.0.0.1:**")
        assert popup.evaluate("window.opener === null")
        assert popup.evaluate("location.origin") != page.evaluate("location.origin")
        if name == "audio":
            expect(popup.locator("iframe")).to_have_attribute("sandbox", "allow-scripts")
            expect(popup.frame_locator("iframe").locator("h1")).to_have_text("Audio listo")
        else:
            expect(popup.locator("h1")).to_have_text("prueba/guide")
            expect(popup.locator("#content")).to_contain_text("<h1>Ejemplo en texto</h1>")
            popup.fill("input[type=search]", "py")
            popup.locator("nav button").click()
            expect(popup.locator("#content")).to_contain_text("def saludar")
            check_width(popup, "html")
            popup.fill("[data-param=nombre]", "Luna")
            popup.once("dialog", lambda dialog: dialog.dismiss())
            popup.click("form button")
            expect(popup.locator("#output")).to_be_hidden()
            if docker:
                popup.once("dialog", lambda dialog: dialog.accept())
                popup.click("form button")
                expect(popup.locator("#output")).to_have_text("Hola Luna", timeout=130000)
        popup.close()
    for count in (2, 1, 0):
        el("[data-discard]").first.click()
        page.click("#dialog .primary")
        expect(el("[data-discard]")).to_have_count(count)
    assert not errors, errors


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as home, sync_playwright() as pw, patch("repo_review.download", download):
        server = mark.create_server(Path(home), 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        try:
            docker = os.environ.get("KOWALSKI_TEST_DOCKER") == "1"
            run(browser.new_page(), server, docker)
            print("Repositorios verificados en Chromium" + (" y Docker" if docker else ""))
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
            server.mark.repositories.close()
