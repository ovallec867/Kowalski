"""Catálogo privado de agentes y modelos. La vista pública nunca contiene tokens."""

import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import tempfile
import threading

import brain
import safe_http

_WRITE = threading.Lock()
_STALE = "Otro cambio se guardó antes. Actualiza el catálogo y vuelve a intentarlo."
_BAD_FILE = "No se pudo leer catalog.json. Revisa el archivo o restaura una copia."
_LIMIT = 4 * 1024 * 1024
_IMPORT = {"name", "model", "provider", "endpoint", "temperature", "context", "max_tokens",
           "vision", "active", "revision", "imported"}


def _text(value, label, maximum, *, optional=False):
    if not isinstance(value, str) or len(value) > maximum or "\0" in value:
        raise ValueError(f"El campo {label} admite hasta {maximum} caracteres.")
    if not value.strip() and not optional:
        raise ValueError(f"Completa el campo {label}.")
    return value.strip()


def _flag(data, key, fallback=False):
    value = data.get(key, fallback)
    if type(value) is not bool:
        raise ValueError(f"El campo {key} debe ser verdadero o falso.")
    return value


def _agent(data):
    name = _text(data.get("name"), "nombre", 32)
    if (not name[0].isalpha() or not re.fullmatch(r"[\w-]+", name)
            or brain._plain(name) == "equipo"):
        raise ValueError("Empieza con una letra y usa solo letras, números, guiones o _. Equipo está reservado.")
    return dict(id=data["id"], name=name, role=_text(data.get("role"), "rol", 120),
                description=_text(data.get("description"), "descripción", 2000),
                model=_text(data.get("model", ""), "modelo", 180, optional=True))


def _model(data, previous=None):
    provider = data.get("provider", "ollama")
    model = _text(data.get("model"), "identificador del modelo", 180)
    if re.search(r"^[./~]|\\|\.\.|:/|^file:|\s|[\x00-\x1f\x7f]", model, re.I):
        raise ValueError("Usa un identificador del modelo sin espacios, rutas de archivos ni URL.")
    name = _text(data.get("name"), "nombre", 120)
    context = data.get("context", 4096)
    temperature = data.get("temperature", 0.35)
    maximum = data.get("max_tokens", 900)
    if type(context) is not int or not 512 <= context <= 131072:
        raise ValueError("El contexto debe estar entre 512 y 131072 tokens.")
    if type(temperature) not in (int, float) or not 0 <= temperature <= 2:
        raise ValueError("La temperatura debe estar entre 0 y 2.")
    if type(maximum) is not int or not 1 <= maximum <= min(context, 32768):
        raise ValueError("La salida debe estar entre 1 y 32768 tokens y caber en el contexto.")
    endpoint = _text(data.get("endpoint", ""), "URL", 2048, optional=True)
    token = _text(data.get("token", ""), "token", 4096, optional=True)
    clear = _flag(data, "clear_token")
    if token and (clear or not re.fullmatch(r"[!-~]+", token)):
        raise ValueError("Revisa el token o elige eliminarlo.")
    if provider == "openai":
        endpoint = safe_http.validate_url(endpoint).rstrip("/")
        if endpoint.endswith("/v1"):
            endpoint = safe_http.validate_url(endpoint + "/chat/completions")
        if not endpoint.endswith("/chat/completions"):
            raise ValueError("La URL debe terminar en /v1 o /chat/completions.")
        if not token and not clear and previous and endpoint == previous["endpoint"]:
            token = previous.get("token", "")
        if token and (token in endpoint or token in (model, name)):
            raise ValueError("Guarda la clave únicamente en el campo privado del modelo.")
    elif provider == "ollama":
        if endpoint or token:
            raise ValueError("Para Ollama local deja la URL y el token vacíos.")
        if not brain._local({"model": model}):
            raise ValueError("Usa un modelo local de Ollama.")
    else:
        raise ValueError("Elige Ollama o una API compatible con OpenAI.")
    return dict(id=data["id"], name=name, provider=provider, model=model, endpoint=endpoint,
                context=context, temperature=temperature, max_tokens=maximum,
                active=_flag(data, "active", True), vision=_flag(data, "vision"), token=token)


def _detected(tag, used_ids):
    digest = hashlib.sha256(tag.encode()).hexdigest()
    key = "local-" + digest[:20]
    while key in used_ids:
        key += "-"
    # Es una indicación inicial. La API /show comprueba la capacidad al usar la imagen.
    visual = bool(re.search(r"vision|[-.]vl|llava|gemma3:|minicpm-v|moondream", tag, re.I))
    return dict(id=key, name=tag[:120], model=tag, provider="ollama", endpoint="", context=4096,
                temperature=0.35, max_tokens=900, active=True, vision=visual, token="")


def _profiles(state, tags):
    result = {m["id"]: m for m in state["models"]}
    saved = {m["model"] for m in state["models"] if m["provider"] == "ollama"}
    for tag in tags:
        if tag not in saved:
            try:
                item = _model(_detected(tag, result))
            except ValueError:
                continue
            result[item["id"]] = item
            saved.add(tag)
    return result


def _snapshot(state, tags):
    models = []
    for item in _profiles(state, tags).values():
        public = item.copy()
        public["has_token"] = bool(public.pop("token"))
        models.append(public)
    active = {a["id"] for a in state["agents"]}
    templates = [a for a in brain.default_agents() if a["id"] not in active]
    return dict(revision=state["revision"], agents=state["agents"], models=models,
                templates=templates)


class Registry:
    def __init__(self, home: Path):
        home = Path(home)
        home.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.path = home / "catalog.json"

    def _read(self):
        try:
            meta = self.path.lstat()
        except FileNotFoundError:
            return dict(revision=0, agents=brain.default_agents(), models=[])
        if not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1 or meta.st_size > _LIMIT:
            raise ValueError(_BAD_FILE)
        try:
            state = json.loads(self.path.read_text(encoding="utf8"))
            agents = [_agent(row) for row in state["agents"]]
            models = [_model(row) for row in state["models"]]
            ids = {row["id"] for row in agents + models}
            if (type(state["revision"]) is not int or state["revision"] < 0 or
                    not all(isinstance(key, str) and key for key in ids) or
                    len(ids) != len(agents) + len(models) or
                    not any(a["id"] == "mark" for a in agents)):
                raise ValueError
            return dict(revision=state["revision"], agents=agents, models=models)
        except (AttributeError, ValueError, KeyError, TypeError, RecursionError):
            raise ValueError(_BAD_FILE) from None

    def _store(self, state):
        encoded = json.dumps(state, ensure_ascii=False, indent=2, allow_nan=False).encode()
        if len(encoded) > _LIMIT:
            raise ValueError("El catálogo supera los 4 MiB permitidos.")
        with _WRITE:
            # La detección de modelos terminó antes de adquirir el bloqueo.
            if self._read()["revision"] != state["revision"] - 1:
                raise ValueError(_STALE)
            tmp = tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False)
            temporary = Path(tmp.name)
            try:
                with tmp:
                    tmp.write(encoded)
                    tmp.flush()
                    os.fsync(tmp.fileno())
                temporary.replace(self.path)
            finally:
                temporary.unlink(missing_ok=True)

    def snapshot(self, installed=None):
        return _snapshot(self._read(), brain.models() if installed is None else installed)

    def lead_name(self):
        try:
            return next(a["name"] for a in self._read()["agents"] if a["id"] == "mark")
        except (OSError, ValueError):
            return "Mark"

    def agent_names(self):
        return [a["name"] for a in self._read()["agents"]]

    def save_agent(self, data):
        return self._save("agents", data)

    def save_model(self, data):
        return self._save("models", data)

    def _for_write(self, data):
        if not isinstance(data, dict):
            raise ValueError("Envía un objeto JSON.")
        state = self._read()
        if type(data.get("revision")) is not int or data["revision"] != state["revision"]:
            raise ValueError(_STALE)
        return state

    def delete_agent(self, data):
        state = self._for_write(data)
        key = _text(data.get("id"), "identificador", 180)
        if key == "mark":
            raise ValueError("El agente principal coordina las respuestas y debe permanecer en el equipo.")
        remaining = [a for a in state["agents"] if a["id"] != key]
        if len(remaining) == len(state["agents"]):
            raise ValueError("Ese agente ya no existe. Actualiza el catálogo.")
        tags = brain.models()
        state["agents"] = remaining
        state["revision"] += 1
        self._store(state)
        return _snapshot(state, tags)

    def _save(self, group, data):
        state = self._for_write(data)
        key = _text(data.get("id", ""), "identificador", 180, optional=True)
        if _flag(data, "imported"):
            if (group != "models" or data.keys() - _IMPORT or
                    not {"name", "model", "provider"} <= data.keys()):
                raise ValueError("Importa una definición nueva sin identificador interno ni credenciales.")
        tags = brain.models()
        models = _profiles(state, tags)
        agents = {a["id"]: a for a in state["agents"]}
        old = (models if group == "models" else agents).get(key)
        if key and not old:
            raise ValueError("Ese elemento ya no existe. Actualiza el catálogo.")
        if "restore" in data:
            template = _text(data["restore"], "plantilla", 32)
            defaults = {a["id"]: a for a in brain.default_agents()}
            if (group != "agents" or key or template not in defaults or
                    template in agents or template in models):
                raise ValueError("Esa plantilla no está disponible. Actualiza el catálogo.")
            key, old = template, defaults[template]
        elif not key:
            key = group[0] + "-" + secrets.token_hex(10)
        fields = {**(old or {}), **data, "id": key}
        if group == "agents":
            item = _agent(fields)
            if any(brain._plain(a["name"]) == brain._plain(item["name"]) and a["id"] != key
                   for a in state["agents"]):
                raise ValueError("Ya hay un agente con ese nombre.")
            choice = item["model"]
            if choice:
                if choice not in models:
                    raise ValueError("Elige un modelo del catálogo.")
                if not any(m["id"] == choice for m in state["models"]):
                    # Mantener la asignación aunque Ollama se desconecte.
                    state["models"].append(models[choice])
        else:
            # Nunca transferir una credencial de un destino anterior al editar.
            fields["token"] = data.get("token", "")
            item = _model(fields, old)
            if old is None and item["provider"] == "ollama":
                # Conservar la selección general al guardar un perfil para una etiqueta detectada.
                saved = {m["id"] for m in state["models"]}
                for row in models.values():
                    if row["id"] not in saved and row["model"] == item["model"]:
                        key = item["id"] = row["id"]
                        break
        rows = {row["id"]: row for row in state[group]}
        rows[key] = item
        state[group] = list(rows.values())
        state["revision"] += 1
        self._store(state)
        return _snapshot(state, tags)

    def answer(self, text, history, memory, model="", image=""):
        state = self._read()
        saved = {m["id"]: m for m in state["models"]}
        tags = None

        def resolve(choice, vision):
            nonlocal tags
            profile = saved.get(choice)
            if profile and not profile["active"]:
                raise brain._OllamaError("El modelo asignado está desactivado. Actívalo o elige otro.")
            if profile and profile["provider"] == "openai":
                if vision and not profile["vision"]:
                    raise brain._OllamaError("Elige un modelo con visión para Iris.")
                return profile
            if tags is None:
                tags = brain._catalog()
            profiles = _profiles(state, tags)
            available = {}
            for item in profiles.values():
                if item["provider"] != "ollama" or not item["active"]:
                    continue
                if vision and item["id"] in saved and not item["vision"]:
                    continue
                available.setdefault(item["model"], item)
            if choice:
                # Las configuraciones previas guardaban el nombre de Ollama directamente.
                profile = profiles.get(choice) or available.get(choice)
                if not profile:
                    raise brain._OllamaError("El modelo elegido no está instalado o está desactivado.")
            if vision and ((profile and profile["id"] in saved and not profile["vision"])
                           or (tags and not available)):
                raise brain._OllamaError("Elige un modelo con visión para Iris.")
            enabled = [tag for tag in tags if tag in available]
            if not enabled and tags and not choice:
                raise brain._OllamaError("Activa un modelo local instalado en Ajustes.")
            selected = brain._choose(profile["model"] if profile else "", vision, enabled)
            selected_profile = profile or available[selected]
            if selected_profile["id"] in saved:
                return selected_profile
            # Mantener el ajuste dinámico original para modelos detectados sin editar.
            return {"model": selected}

        return brain.answer(text, history, memory, model, image, agents=state["agents"], resolve=resolve)
