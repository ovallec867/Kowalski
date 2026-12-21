"""Órdenes limitadas al reproductor de esta pestaña de Mark."""
import re
import unicodedata


_TRACK = r"(?: (?:la (?:musica|cancion)|el (?:video|reproductor)|you ?tube))?"
_CONTROLS = (
    (r"(?:pausa|pausar|pon en pausa)" + _TRACK, "pause", "Voy a pausar la reproducción."),
    (r"(?:reanuda|reanudar|continua|sigue|reproduce)" + _TRACK, "play", "Voy a reanudar la reproducción."),
    (r"(?:adelanta|avanza)(?: (?:10|diez) segundos)?", "forward", "Voy a avanzar diez segundos."),
    (r"(?:retrocede|devuelve|atrasa)(?: (?:10|diez) segundos)?", "back", "Voy a retroceder diez segundos."),
    (r"sube (?:el )?volumen" + r"(?: de (?:la musica|you ?tube))?", "up", "Voy a subir el volumen del vídeo."),
    (r"baja (?:el )?volumen" + r"(?: de (?:la musica|you ?tube))?", "down", "Voy a bajar el volumen del vídeo."),
    (r"(?:deten|para|quita|cierra) (?:la musica|la cancion|el reproductor|el video)", "stop", "Cerré el reproductor."),
    (r"(?:abre|muestra|activa) (?:la )?isla(?: dinamica)?", "show", "Aquí tienes la isla dinámica."),
    (r"(?:oculta|cierra|quita) (?:la )?isla(?: dinamica)?", "hide", "Oculté la isla de escritorio."),
)
# «Sigue» o «continúa» por sí solas suelen pedir que el asistente siga hablando.
_AMBIGUOUS = {"sigue", "continua", "devuelve", "avanza", "reproduce"}


def playback_control(text):
    if len(text) > 100:
        return None
    plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))
    plain = re.sub(r",? por favor$", "", " ".join(plain.split()).strip("¡!."))
    if plain in _AMBIGUOUS:
        return None
    for pattern, action, reply in _CONTROLS:
        if re.fullmatch(pattern, plain):
            return action, reply
    return None
