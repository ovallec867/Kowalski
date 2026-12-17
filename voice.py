"""Dictado local en español. Solo la instalación necesita conexión."""

import argparse
import hashlib
import json
from pathlib import Path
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
