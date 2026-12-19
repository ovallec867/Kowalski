"""Prueba de voz en Chromium. --install prueba también las voces reales en una carpeta temporal."""

from pathlib import Path
import shutil
import sys
import tempfile
import threading

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mark import create_server


def run(page, server, install):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(15000)
    page.goto(f"http://{server.host}/#{server.token}")
    page.wait_for_selector("#model-text:not(:empty)")
    page.evaluate("""() => {
      const synth = window.speechSynthesis
      synth.getVoices = () => [
        {lang:'es-CO', name:'Servicio', localService:false},
        {lang:'en-US', name:'English', localService:true},
        {lang:'es-CO', name:'Local', localService:true},
        {lang:'es-MX', name:'Prueba', localService:true}
      ]
      window.SpeechSynthesisUtterance = class {}
      synth.speak = msg => {window.played=[msg.voice.name,msg.rate,msg.pitch];msg.onend()}
    }""")
    page.click("aside [data-view=settings]")
    page.check("#dark")
    el = page.locator
    expect(el("#speech-native option")).to_have_count(3)
    page.select_option("#speech-native", "es-MX · Prueba")
    page.select_option("#speech [name=pace]", "calm")
    page.click("#speech-preview")
    expect(el("#speech-feedback")).to_have_text("Voz del sistema disponible.")
    assert page.evaluate("window.played") == ["Prueba", .94, .91]
    page.click("#speech-test")
    expect(el("#speech-status")).to_have_text("Voz local disponible.")
    assert server.mark.speech.snapshot()["native"] == "es-MX · Prueba"
    page.click("[data-profile=daniela]")
    if install:
        page.click("#modal button.primary")
        expect(el("#speech-feedback")).to_contain_text("Voces listas", timeout=640000)
        page.click("#speech-preview")
        expect(el("#speech-feedback")).to_have_text("Prueba local terminada.", timeout=80000)
        page.click("[data-profile=claude]")
        page.click("#speech-test")
        expect(el("#speech-status")).to_have_text("Voz neuronal disponible.", timeout=80000)
    else:
        page.click("#modal button:first-child")
        assert not server.mark.speech.snapshot()["installed"]
    page.reload()
    page.wait_for_selector("#model-text:not(:empty)")
    page.click("aside [data-view=settings]")
    selected = "claude" if install else "system"
    expect(el(f"[data-profile={selected}]")).to_have_attribute("aria-pressed", "true")
    expect(el("#speech [name=pace]")).to_have_value("calm")
    for width in (1200, 700, 390, 320):
        page.set_viewport_size({"width": width, "height": 740})
        assert el("#speech").evaluate("el=>el.scrollWidth-el.clientWidth") <= 1
    assert not errors, errors


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, create_server(Path(tmp), 0) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        try:
            run(browser.new_page(), server, "--install" in sys.argv)
            print("Voces verificadas en Chromium")
        finally:
            browser.close()
            server.shutdown()
