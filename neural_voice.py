"""Dos voces Piper opcionales. Solo el instalador necesita red."""

import hashlib
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request
import wave


# Release tts-models de sherpa-onnx. Las fichas MODEL_CARD se conservan con las voces.
BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/"
PACKS = {
    "claude": ("es_MX-claude-high", 21216685, "0f9fc9c07d2e17bdc0f5f33a657addae92085da85704cb86a861e59d32f3bbfa"),
    "daniela": ("es_AR-daniela-high", 35069782, "7218f0a119e4c16533ac187f71ab3019f2092f1594e43fef8392ae1f5b64abab"),
}


def _download(root, pack):
    model, size, digest = PACKS[pack]
    name = "vits-piper-" + model + "-int8"
    archive = root / (name + ".tar.bz2")
    checksum = hashlib.sha256()
    deadline = time.monotonic() + 75
    with urllib.request.urlopen(BASE + archive.name, timeout=20) as response, archive.open("xb") as out:
        while chunk := response.read(128 * 1024):
            if out.tell() + len(chunk) > size or time.monotonic() > deadline:
                raise ValueError("Descarga incompleta.")
            out.write(chunk)
            checksum.update(chunk)
    if checksum.hexdigest() != digest:
        raise ValueError("La descarga no coincide con la voz esperada.")
    with tarfile.open(archive, "r:bz2") as entries:
        for item in entries:
            parts = item.name.split("/")
            if (parts[0] != name or any(p in ("", ".", "..") for p in parts)
                    or "\\" in item.name or ":" in item.name or not (item.isdir() or item.isfile())):
                raise ValueError("Archivo de voz no admitido.")
            if item.isfile():
                path = root.joinpath(*parts)
                path.parent.mkdir(parents=True, exist_ok=True)
                with entries.extractfile(item) as src, path.open("xb") as dest:
                    shutil.copyfileobj(src, dest)
    archive.unlink()


def _python(root):
    return root / "motor" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def _generate(root, profile, text, timeout=60):
    # Sin secretos ni texto personal en argumentos de proceso o mensajes de error.
    audio = subprocess.run(
        [str(_python(root)), "-I", str(Path(__file__).resolve()), str(root), profile],
        input=text.encode("utf8"), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        timeout=timeout, check=True,
    ).stdout
    if not audio.startswith(b"RIFF") or not 44 < len(audio) <= 6000000:
        raise ValueError("Audio local no válido.")
    return audio


class NeuralVoices:
    def __init__(self, home):
        self.root = home / "lectura-v1"
        self._worker = threading.Lock()

    def ready(self):
        return (not self.root.is_symlink() and _python(self.root).is_file()
                and (self.root / "listo").is_file())

    def install(self):
        if not self._worker.acquire(blocking=False):
            raise ValueError("La voz local está ocupada. Inténtalo en un momento.")
        try:
            if self.ready():
                return
            if self.root.exists() or self.root.is_symlink():
                raise RuntimeError("La carpeta lectura-v1 ya existe. Revisa VOICE.md.")
            with tempfile.TemporaryDirectory(dir=self.root.parent) as tmp:
                root = Path(tmp) / "voces"
                root.mkdir()
                for pack in PACKS:
                    _download(root, pack)
                for command, timeout in (
                    ([sys.executable, "-I", "-m", "venv", str(root / "motor")], 60),
                    ([str(_python(root)), "-I", "-m", "pip", "install", "--disable-pip-version-check",
                      "--only-binary=:all:", "sherpa-onnx==1.13.8"], 220),
                ):
                    subprocess.run(command, check=True, timeout=timeout, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                for pack in PACKS:
                    _generate(root, pack, "Hola.", timeout=35)
                (root / "listo").touch()
                root.rename(self.root)
        except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError):
            raise RuntimeError("No pude instalar las voces. Revisa la conexión y VOICE.md.") from None
        finally:
            self._worker.release()

    def synthesize(self, profile, text):
        if profile not in PACKS or not self.ready():
            raise ValueError("Elige una voz instalada.")
        if len(text) > 300:
            raise ValueError("Divide la lectura en fragmentos de hasta 300 caracteres.")
        if not self._worker.acquire(blocking=False):
            raise ValueError("La voz local está ocupada.")
        try:
            return _generate(self.root, profile, text)
        except (OSError, ValueError, subprocess.SubprocessError):
            raise RuntimeError("No pude reproducir la voz neuronal en este equipo.") from None
        finally:
            self._worker.release()


def _render(root, profile, text):
    import array
    import sherpa_onnx as sh

    model = PACKS[profile][0]
    folder = root / ("vits-piper-" + model + "-int8")
    vits = sh.OfflineTtsVitsModelConfig(model=str(folder / (model + ".onnx")),
                                       tokens=str(folder / "tokens.txt"),
                                       data_dir=str(folder / "espeak-ng-data"))
    config = sh.OfflineTtsConfig(model=sh.OfflineTtsModelConfig(vits=vits, num_threads=2))
    audio = sh.OfflineTts(config).generate(text, speed=0.96 if profile == "claude" else 1.0)
    pcm = array.array("h", (int(max(-1, min(1, x)) * 32767) for x in audio.samples))
    if sys.byteorder != "little":
        pcm.byteswap()
    data = io.BytesIO()
    with wave.open(data, "wb") as wav:
        wav.setparams((1, 2, audio.sample_rate, 0, "NONE", "NONE"))
        wav.writeframes(pcm.tobytes())
    return data.getvalue()


if __name__ == "__main__":
    sys.stdout.buffer.write(_render(Path(sys.argv[1]), sys.argv[2], sys.stdin.buffer.read(1200).decode("utf8")))
