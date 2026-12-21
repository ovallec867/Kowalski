"""Recorre la isla con una API de YouTube simulada, sin red, cuentas ni micrófono físico."""
from pathlib import Path
import os
import shutil
import sys
import tempfile
import threading
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mark

SONG = "Mark, coloca YouTube, reproduce Vicente Fernández El Rey, la canción"
VIDEO = "Abc123_-456"
API = """
window.YT={Player:class {
 constructor(id,options){
  window.video=this
  this.events=options.events
  this.options=options
  this.time=options.playerVars.start||65
  this.volume=70
  this.state=5
  const box=document.getElementById(id)
  box.textContent='Prueba de reproducción · YouTube'
  box.style='display:grid;place-items:center;color:#bca8e8;font:14px system-ui;background:#171521'
  setTimeout(()=>this.events.onReady({target:this}),10)
 }
 getPlayerState(){return this.state}
 getCurrentTime(){return this.time}
 getDuration(){return 191}
 getVolume(){return this.volume}
 setVolume(n){this.volume=n}
 getVideoData(){return {title:'Vicente Fernández · El Rey'}}
 playVideo(){this.change(1)}
 pauseVideo(){this.change(2)}
 change(n){this.state=n;this.events.onStateChange({data:n,target:this})}
 seekTo(time){this.time=time}
}}
window.onYouTubeIframeAPIReady()
"""


def run(page, server, search, native=False):
    errors, requests, events = [], [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(15000)
    page.add_init_script("""window.SpeechRecognition=class {
      start(){this.onresult({results:[[{transcript:window.transcript}]]})}
      stop(){this.onend()}
    }""")

    def external(route):
        requests.append(route.request.url)
        if route.request.url == "https://www.youtube.com/iframe_api":
            route.fulfill(content_type="text/javascript", body=API)
        else:
            route.abort()

    def desktop(payload):
        if payload["op"] == "open":
            return {"session": "local-window"}
        assert payload["session"] == "local-window"
        if payload["op"] == "close":
            return {"closed": True}
        assert set(payload) == {"op", "session", "state", "title", "time", "duration", "mic"}
        return {"events": [events.pop(0)] if events else [], "closed": False}

    if not native:
        server.mark.island.request = desktop
    page.route("https://**/*", external)
    page.goto(f"http://{server.host}/#{server.token}")
    page.wait_for_function("()=>typeof view!=='undefined'&&view==='chat'")
    el = page.locator

    def send(text):
        el("#text").fill(text)
        page.click("#send")
        expect(el("#send")).to_be_enabled()

    def player():
        return page.frame(url=server.player.origin + "/")

    stage = el("#music-stage")
    page.click("#music-open")
    page.click("#music-sample")
    page.click("#music-dialog button[type=submit]")
    expect(el(".music-choice")).to_be_visible()
    page.click("[data-no]")
    expect(el("#messages")).to_contain_text("cancelada")
    expect(stage).to_be_hidden()
    search.assert_not_called()
    assert not requests
    send(SONG)
    search.assert_not_called()
    page.click("[data-playback=island]")
    expect(stage).to_have_attribute("data-state", "playing", timeout=18000)
    expect(el("#music-title")).to_have_text("Vicente Fernández · El Rey")
    expect(el("#music-pin")).to_have_attribute("aria-pressed", "true")
    assert requests == ["https://www.youtube.com/iframe_api"]
    assert player().evaluate("video.options.videoId") == VIDEO
    assert not player().evaluate("sessionStorage.getItem('key')")
    assert not player().evaluate("document.referrer")
    assert not player().evaluate("location.href").endswith(server.token)
    for width,height in ((1440,900),(1200,720),(910,765),(768,1024),(390,844),(320,640)):
        page.set_viewport_size({"width":width,"height":height})
        assert stage.evaluate("e=>e.scrollWidth<=e.clientWidth+1"),width
        assert page.evaluate("document.body.scrollWidth<=innerWidth+1"),width
    page.set_viewport_size({"width":1366,"height":900})
    page.click("[data-music=toggle]")
    expect(stage).to_have_attribute("data-state","paused")
    page.click("[data-music=forward]")
    expect(el("#music-time")).to_contain_text("1:15")
    # Comprueba los controles de la ventana alternativa en un documento sin clave.
    page.evaluate("""() => {
      const doc = document.implementation.createHTMLDocument()
      doc.body.append(doc.createElement('p'))
      const reflect = Island.floatingControls(doc)
      if (!reflect() || !doc.querySelector('p').textContent.includes('El Rey')) throw Error('Ventana sin título')
      doc.querySelectorAll('button')[1].click()
    }""")
    expect(stage).to_have_attribute("data-state","playing")
    page.click("[data-music=toggle]")
    expect(stage).to_have_attribute("data-state","paused")
    send("Mark, retrocede diez segundos")
    expect(el("#music-time")).to_contain_text("1:05")
    send("Sube el volumen")
    player().wait_for_function("video.volume===80")
    if native:
        send("Reanuda la canción")
    else:
        events.append("toggle")
    expect(stage).to_have_attribute("data-state", "playing")
    page.evaluate("window.postMessage({type:'status',state:'error'},location.origin)")
    send("Pausa la música")
    expect(stage).to_have_attribute("data-state","paused")
    player().evaluate("video.events.onAutoplayBlocked()")
    expect(stage).to_have_attribute("data-state","blocked")
    player().evaluate("""video.getVideoData=()=>({title:'<img src=x>'})""")
    player().evaluate("video.playVideo()")
    expect(el("#music-title")).to_have_text("<img src=x>")
    expect(el("#music-title img")).to_have_count(0)
    player().evaluate("video.events.onError({data:150})")
    expect(stage).to_have_attribute("data-state","error")
    expect(el("#music-link")).to_have_attribute("href","https://www.youtube.com/watch?v="+VIDEO)
    page.click("[data-music=stop]")
    expect(stage).to_be_hidden()
    search.return_value=""
    send(SONG)
    page.click("[data-playback=island]")
    expect(el("#music-link")).to_contain_text("Abrir resultados")
    expect(el("#music-link")).to_have_attribute("href",search.call_args.args[0])
    expect(el("#music-frame iframe")).to_have_count(0)
    page.click("[data-music=stop]")
    search.return_value=VIDEO
    page.click("#music-open")
    page.check("#music-auto")
    page.click("#music-dialog .starter-close")
    # El permiso opcional no alcanza al texto, los enlaces o la apertura de aplicaciones.
    send(SONG)
    expect(el(".music-choice")).to_be_visible()
    page.click("[data-no]")
    expect(el("#send")).to_be_enabled()
    page.evaluate("s=>window.transcript=s",SONG)
    page.click("#voice")
    page.click("#dialog .primary")
    expect(el("#dialog")).to_contain_text("Dictado del navegador")
    page.click("#dialog .primary")
    expect(stage).to_have_attribute("data-state","playing")
    expect(el("#messages [data-yes]")).to_have_count(0)
    expect(el("#voice")).to_have_attribute("aria-label","Modo voz")
    send("Detén la música")
    expect(stage).to_be_hidden()
    if not native:
        page.click("#music-open")
        page.click("#music-desktop")
        events.append("mic")
        expect(stage).to_be_visible()
        expect(stage).to_have_attribute("data-state","playing")
        page.evaluate("window.transcript='Pausa la música'")
        events.append("mic")
        expect(stage).to_have_attribute("data-state","paused")
        send("Detén la música")
        expect(stage).to_be_hidden()
    page.evaluate("window.transcript='Abre Steam'")
    page.click("#voice")
    page.click("#dialog .primary")
    expect(el("[data-yes]")).to_have_text("Abrir aplicación")
    page.click("[data-no]")
    page.reload()
    expect(el("#music-auto")).not_to_be_checked()
    expect(stage).to_be_hidden()
    assert not errors, errors


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, mark.create_server(Path(tmp), 0) as server, sync_playwright() as pw, \
            patch("actions._first_video", return_value=VIDEO) as search, patch("voice.available", return_value=False), \
            patch("actions.execute", side_effect=AssertionError("Acción externa inesperada")), \
            patch("brain._catalog", return_value=[]):
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        try:
            run(browser.new_page(reduced_motion="reduce",color_scheme="dark"),server,search,
                os.environ.get("KOWALSKI_TEST_ISLAND")=="1")
            print("Isla, permisos por voz y reproductor simulado verificados en Chromium")
        finally:
            browser.close()
            server.shutdown()
