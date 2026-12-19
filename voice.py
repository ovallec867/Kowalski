"""Dictado local en español y lectura opcional por una API elegida por el usuario."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading


RATE = 16_000
MAX_BYTES = 45 * RATE * 2
HOME = Path.home() / ".kowalski"
ENGINE = HOME / "voz"
PYTHON = ENGINE / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
MODEL = HOME / "vosk-model-small-es-0.42"
URL = f"https://alphacephei.com/vosk/models/{MODEL.name}.zip"
SHA256 = "09b239888f633ef2f0b4e09736e3d9936acfd810bc65d53fad45261762c6511f"
_lock = threading.Lock()


class Speech:
    """Salida de voz. El dictado de Vosk funciona de manera independiente."""

    DEFAULTS = dict(enabled=False, url="", provider="openai", model="tts-1",
                    voice="alloy", header="Authorization", profile="system", native="", style="normal")
    HEADERS = ("Authorization", "X-API-Key", "xi-api-key")
    AUDIO = {"audio/mpeg", "audio/mp3", "audio/wav", "audio/x-wav", "audio/ogg",
             "audio/aac", "audio/mp4", "audio/webm", "audio/flac"}

    def __init__(self, home: Path):
        # Vosk ejecuta este archivo con -I sin añadir el proyecto a sys.path.
        from neural_voice import NeuralVoices

        self.neural = NeuralVoices(home)
        self._lock = threading.RLock()
        self._path = home / "speech.json"
        self._key = home / "speech.key"
        self._settings = self.DEFAULTS.copy()
        self._token = ""
        try:
            if self._path.is_file() and not self._path.is_symlink():
                self._settings = self._parse(json.loads(self._path.read_text("utf-8")))
            if self._key.is_file() and not self._key.is_symlink():
                secret = json.loads(self._key.read_text("utf-8"))
                if secret.get("binding") == self._binding(self._settings):
                    self._token = self._check_token(secret["token"])
        except (ValueError, OSError, TypeError, KeyError, AttributeError):
            self._settings = self.DEFAULTS.copy()
            self._token = ""

    @staticmethod
    def _binding(settings):
        # A key left behind after a crash must not reach a different destination.
        fields = [settings[k] for k in ("url", "provider", "header")]
        return hashlib.sha256(json.dumps(fields).encode()).hexdigest()

    @staticmethod
    def _check_token(token):
        if not isinstance(token, str) or not re.fullmatch(r"[!-~]{0,2048}", token):
            raise ValueError("La clave debe tener hasta 2048 caracteres, sin espacios ni saltos.")
        return token

    @classmethod
    def _parse(cls, data):
        # El proceso de Vosk se ejecuta con Python aislado, sin módulos del proyecto.
        import safe_http

        settings = {k: data.get(k, default) for k, default in cls.DEFAULTS.items()}
        if not isinstance(settings["enabled"], bool) or not all(
                isinstance(v, str) for k, v in settings.items() if k != "enabled"):
            raise ValueError("Revisa los campos de voz.")
        if settings["provider"] not in ("openai", "elevenlabs", "simple") or settings["header"] not in cls.HEADERS:
            raise ValueError("Selecciona un formato y una cabecera de voz válidos.")
        from neural_voice import PACKS
        if (settings["profile"] not in ("system", *PACKS) or
                settings["style"] not in ("normal", "calm", "quick") or
                len(settings["native"]) > 300 or not settings["native"].isprintable()):
            raise ValueError("Revisa la voz y el ritmo elegidos.")
        url = settings["url"].strip()
        if settings["enabled"] and not url:
            raise ValueError("Indica la dirección de la API de voz.")
        settings["url"] = safe_http.validate_url(url) if url else ""
        for name in ("model", "voice"):
            value = settings[name].strip()
            if (len(value) > 160 or not value and settings["enabled"] and settings["provider"] != "simple"
                    or any(not c.isprintable() for c in value)):
                raise ValueError("Revisa el modelo y la voz. Usa hasta 160 caracteres por campo.")
            settings[name] = value
        if (settings["enabled"] and settings["provider"] == "elevenlabs"
                and not re.fullmatch(r"[a-zA-Z0-9_-]+", settings["voice"])):
            raise ValueError("Indica el identificador de voz de ElevenLabs.")
        return settings

    @staticmethod
    def _write(path, data):
        f = tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False)
        tmp = Path(f.name)
        try:
            with f:
                json.dump(data, f)
            tmp.chmod(0o600)
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)

    def snapshot(self):
        with self._lock:
            return {**self._settings, "has_key": bool(self._token), "installed": self.neural.ready()}

    def install(self):
        self.neural.install()
        return self.snapshot()

    def save(self, data):
        with self._lock:
            settings = self._parse({**self._settings, **data})
            if settings["profile"] != "system" and not self.neural.ready():
                raise ValueError("Instala las dos voces antes de elegir una de ellas.")
            binding = self._binding(settings)
            token = self._check_token(data.get("token", ""))
            if data.get("clear_token") is True:
                token = ""
            elif not token and binding == self._binding(self._settings):
                token = self._token
            if token and not settings["url"]:
                raise ValueError("Define la dirección de voz antes de guardar una clave.")
            for secret in (token, self._token):
                if secret and (secret in settings["url"] or secret in (settings["model"], settings["voice"], settings["native"])):
                    raise ValueError("Escribe la clave únicamente en su campo privado.")
            try:
                if token:
                    self._write(self._key, {"binding": binding, "token": token})
                else:
                    self._key.unlink(missing_ok=True)
                self._write(self._path, settings)
            except OSError:
                raise RuntimeError("No se pudieron guardar los ajustes de voz.") from None
            self._settings, self._token = settings, token
            return self.snapshot()

    def synthesize(self, text: str, local: str = ""):
        import safe_http

        if not isinstance(text, str) or not text.strip() or len(text) > 1600:
            raise ValueError("La lectura necesita un texto de hasta 1600 caracteres.")
        with self._lock:
            settings, token = self._settings, self._token
        # Una prueba local nunca se reenvía al proveedor, incluso con una API activa.
        if local or not settings["enabled"] and settings["profile"] != "system":
            audio = self.neural.synthesize(local or settings["profile"], text)
            return {"mime": "audio/wav", "audio": base64.b64encode(audio).decode("ascii")}
        if not settings["enabled"]:
            raise ValueError("Activa la API de voz para probarla.")
        url = settings["url"]
        headers = {}
        if token:
            name = settings["header"]
            headers[name] = ("Bearer " if name == "Authorization" else "") + token
        if settings["provider"] == "openai":
            payload = dict(input=text, model=settings["model"], voice=settings["voice"])
        elif settings["provider"] == "elevenlabs":
            url = url.rstrip("/") + "/" + settings["voice"]
            payload = dict(text=text, model_id=settings["model"])
        else:
            payload = dict(text=text)
        try:
            mime, audio = safe_http.post_audio(url, payload, headers=headers)
            mime = mime.lower().split(";")[0].strip()
            if (mime not in self.AUDIO or not audio or len(audio) > 6_000_000
                    or token and token.encode() in audio):
                raise ValueError
            return {"mime": mime, "audio": base64.b64encode(audio).decode("ascii")}
        except Exception:
            # Neither provider errors nor response bodies belong in UI messages or logs.
            raise RuntimeError("La API de voz falló. Revisa la URL, la clave y el formato de audio.") from None


def available() -> bool:
    return (PYTHON.is_file() and (ENGINE / "listo").is_file()
            and (MODEL / "am/final.mdl").is_file())


def _run(pcm: bytes) -> str:
    # Keep the optional dependencies and native decoder outside the web server.
    result = subprocess.run(
        [str(PYTHON), "-I", str(Path(__file__).resolve()), "--decode"],
        input=pcm, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=60, check=True,
    )
    return result.stdout.decode("utf-8").strip()


def transcribe(pcm: bytes) -> str:
    """PCM mono de 16 bits con signo, little endian, a 16 kHz."""
    if not isinstance(pcm, bytes) or not pcm or len(pcm) % 2 or len(pcm) > MAX_BYTES:
        raise ValueError("Envía una grabación válida de hasta 45 segundos.")
    if not available():
        raise RuntimeError("Falta instalar el dictado local. Consulta VOICE.md.")
    if not _lock.acquire(blocking=False):
        raise RuntimeError("Estoy transcribiendo otro audio. Inténtalo en un momento.")
    try:
        text = _run(pcm)
    except (OSError, UnicodeError, subprocess.SubprocessError) as error:
        raise RuntimeError("No pude usar el dictado local. Revisa VOICE.md.") from error
    finally:
        _lock.release()
    if not text:
        raise ValueError("No entendí la grabación. Prueba a hablar más cerca del micrófono.")
    return text


def _decode(pcm: bytes) -> str:
    import vosk

    vosk.SetLogLevel(-1)
    # Explicit path prevents Vosk's language-based automatic online lookup.
    model = vosk.Model(model_path=str(MODEL))
    decoder = vosk.KaldiRecognizer(model, RATE)
    parts = []
    for offset in range(0, len(pcm), 8000):
        if decoder.AcceptWaveform(pcm[offset:offset + 8000]):
            parts.append(json.loads(decoder.Result())["text"])
    parts.append(json.loads(decoder.FinalResult())["text"])
    return " ".join(part.strip() for part in parts if part.strip())


def _install_model(archive: Path | None) -> None:
    import urllib.request
    import zipfile

    if MODEL.exists():
        return
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        print("Verificando el modelo de español de Vosk (40 MB)…", flush=True)
        if archive is None:
            archive = Path(tmp) / "es.zip"
            with urllib.request.urlopen(URL, timeout=90) as response:
                archive.write_bytes(response.read(41_000_000))
        if archive.stat().st_size > 41_000_000 or hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
            raise ValueError("El ZIP del modelo no coincide con la versión esperada.")
        with zipfile.ZipFile(archive) as package:
            package.extractall(tmp)
        (Path(tmp) / MODEL.name).rename(MODEL)


def _install(archive: Path | None) -> None:
    import venv

    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    _install_model(archive)
    if not available():
        print("Preparando el motor de voz en una carpeta privada…", flush=True)
        venv.create(ENGINE, with_pip=True)
        subprocess.run([str(PYTHON), "-I", "-m", "pip", "install",
                        "--disable-pip-version-check", "vosk==0.3.45"], check=True)
    _run(bytes(2 * RATE))
    (ENGINE / "listo").touch()
    print("Dictado en español instalado. Reinicia Mark.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--install", action="store_true", help="instala el dictado en español")
    mode.add_argument("--decode", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--zip", type=Path, help="archivo local del modelo de Vosk")
    args = parser.parse_args()
    if args.install:
        try:
            _install(args.zip)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            sys.exit(f"No pude instalar la voz. {exc}\nConsulta VOICE.md.")
    else:
        sys.stdout.buffer.write(_decode(sys.stdin.buffer.read(MAX_BYTES)).encode("utf-8"))
