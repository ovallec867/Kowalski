"""Transporte limitado a los servicios de conversación y audio elegidos por el usuario."""
import http.client
import ipaddress
import json
import re
import socket
import ssl
import threading
from urllib.parse import urlsplit

_LOCAL = {"localhost", "127.0.0.1", "::1"}
_INVALID = "Usa HTTPS o HTTP local sin credenciales, parámetros ni fragmentos."
_REQUESTS = threading.BoundedSemaphore(6)


def validate_url(url):
    if (not isinstance(url, str) or not url or len(url) > 2048 or not url.isascii()
            or re.search(r"[\s\x00-\x1f\x7f\\@?#%]", url)):
        raise ValueError(_INVALID)
    try:
        parsed = urlsplit(url)
        host, port = parsed.hostname, parsed.port
        if not host or port == 0 or parsed.netloc.endswith(":"):
            raise ValueError
        if parsed.scheme != "https" and not (parsed.scheme == "http" and host in _LOCAL):
            raise ValueError
        if host not in _LOCAL:
            try:
                address = ipaddress.ip_address(host)
            except ValueError:
                if not re.fullmatch(r"[a-z0-9.-]+", host) or "." not in host:
                    raise ValueError
            else:
                if not _public(address):
                    raise ValueError
    except ValueError:
        raise ValueError(_INVALID) from None
    return url


def _public(address):
    return (address.is_global and not address.is_multicast
            and not getattr(address, "ipv4_mapped", None)
            and not getattr(address, "sixtofour", None)
            and not getattr(address, "teredo", None))


def _connect(host, port, timeout):
    # Fijar la IP validada. TLS sigue usando el nombre de dominio para SNI y certificado.
    if host in _LOCAL:
        address = "::1" if host == "::1" else "127.0.0.1"
    else:
        resolved = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        if not resolved or any(not _public(ipaddress.ip_address(r[4][0])) for r in resolved):
            raise ValueError("El destino no es una dirección pública.")
        address = resolved[0][4][0]
    return socket.create_connection((address, port), timeout=timeout)


def _post(url, payload, headers, timeout, limit, accept):
    target = urlsplit(validate_url(url))
    request_headers = {"Content-Type": "application/json", "Accept": accept}
    for key, value in (headers or {}).items():
        if (key.lower() not in {"authorization", "x-api-key", "xi-api-key"}
                or not isinstance(value, str) or not re.fullmatch(r"[ -~]{1,8192}", value)):
            raise ValueError("Cabecera de autenticación no válida.")
        request_headers[key] = value
    if not _REQUESTS.acquire(False):
        raise RuntimeError("Hay demasiadas peticiones en curso. Prueba en unos segundos.")
    conn = None
    try:
        port = target.port or (443 if target.scheme == "https" else 80)
        kind = http.client.HTTPSConnection if target.scheme == "https" else http.client.HTTPConnection
        conn = kind(target.hostname, port, timeout=timeout)
        conn._create_connection = lambda addr, *args: _connect(*addr, timeout)
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode()
        conn.request("POST", target.path or "/", body, request_headers)
        with conn.getresponse() as response:
            if not 200 <= response.status < 300:
                raise RuntimeError(f"El proveedor respondió con HTTP {response.status}.")
            data = response.read(limit + 1)
            if len(data) > limit or not data:
                raise RuntimeError("El proveedor envió una respuesta vacía o demasiado grande.")
            return response.headers.get_content_type(), data
    except (OSError, ssl.SSLError, http.client.HTTPException, UnicodeError):
        raise RuntimeError("No pude comunicarme con el proveedor. Revisa la conexión y el certificado.") from None
    finally:
        if conn:
            conn.close()
        _REQUESTS.release()


def post_json(url, payload, headers=None, timeout=60, limit=4194304):
    _, body = _post(url, payload, headers, timeout, limit, "application/json")
    try:
        value = json.loads(body)
        if isinstance(value, dict):
            return value
    except (ValueError, RecursionError):
        pass
    raise RuntimeError("El proveedor no devolvió un objeto JSON válido.")


def post_audio(url, payload, headers=None, timeout=15, limit=6000000):
    return _post(url, payload, headers, timeout, limit, "audio/*")
