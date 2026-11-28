"""The API key and the little it allows: another app (Zilcho Forge) may test the connection,
ask for subtitles for a video in a collection, and read how that request is going.

There can be several keys, each with a name. A key is shown once when it is made, kept only
as a hash, accepted only in the X-Api-Key header, and opens nothing else.
"""
import hashlib
import json
import os
import secrets
import threading
import time

from .core import ALIASES, Settings, in_folders, media_path

PREFIX = "zsk_"
_FILE = "api_key.json"
MAX_LANGUAGES = 8
MAX_KEYS = 20
MAX_NAME = 60
_LOCK = threading.Lock()


def _path(store):
    return store.config / _FILE


def _saved(store):
    """The saved keys. A single key saved by 0.16 becomes the first of the list."""
    try:
        data = json.loads(_path(store).read_text(encoding="utf-8"))
        if "keys" not in data and isinstance(data.get("hash"), str):
            data = {"keys": [{"id": data["hash"][:12], "name": "Earlier key",
                              "hash": data["hash"], "created": data.get("created")}]}
        return [k for k in data["keys"]
                if isinstance(k.get("hash"), str) and isinstance(k.get("id"), str)]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def _write(store, keys):
    temp = _path(store).with_suffix(".tmp")
    temp.write_text(json.dumps({"keys": keys}), encoding="utf-8")
    try:
        os.chmod(temp, 0o600)
    except OSError:
        pass
    temp.replace(_path(store))


def _hash(key):
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def listing(store):
    """Names and dates only: the keys themselves are not saved."""
    return {"keys": [{"id": k["id"], "name": k.get("name", ""), "created": k.get("created")}
                     for k in _saved(store)]}


def create(store, name):
    """A new named key. This is the only time it can be read."""
    name = str(name).strip()
    if not name or len(name) > MAX_NAME or not name.isprintable():
        raise ValueError(f"Give the key a name of up to {MAX_NAME} characters")
    key = PREFIX + secrets.token_urlsafe(32)
    with _LOCK:
        keys = _saved(store)
        if len(keys) >= MAX_KEYS:
            raise ValueError(f"You can have {MAX_KEYS} keys. Delete one you no longer use first")
        if any(k.get("name", "").casefold() == name.casefold() for k in keys):
            raise ValueError("A key already has that name")
        number = secrets.token_hex(6)
        keys.append({"id": number, "name": name, "hash": _hash(key), "created": time.time()})
        _write(store, keys)
    return {"key": key, "id": number, "name": name}


def remove(store, number):
    with _LOCK:
        keys = _saved(store)
        left = [k for k in keys if k["id"] != number]
        if len(left) == len(keys):
            raise KeyError(number)
        _write(store, left)


def matches(store, key):
    if not key or len(key) > 200:
        return False
    wanted = _hash(key)
    # every saved key is compared, so the time taken says nothing about which one matched
    return sum(secrets.compare_digest(wanted, k["hash"]) for k in _saved(store)) > 0


def find_video(store, root, path):
    """The collection video meant by another app's path. The two apps may see the library
    under different top folders, so leading folders are dropped until a file is found; at
    least its folder and name must match."""
    parts = [p for p in str(path).replace("\\", "/").split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise ValueError("Choose a video inside a collection")
    folders = store.settings().scan_dirs
    shortest = min(len(parts), 2)
    for start in range(0, len(parts) - shortest + 1):
        relative = "/".join(parts[start:])
        if relative.startswith(".") or not in_folders(relative, folders):
            continue
        try:
            found = media_path(root, relative, file=True)
        except (ValueError, OSError):
            continue
        if found.is_file():
            return relative
    raise FileNotFoundError(path)


def request_subtitles(store, root, path, languages):
    """Queue one ordinary subtitle job for these languages, with the other saved settings."""
    if not languages or len(languages) > MAX_LANGUAGES:
        raise ValueError("Choose between 1 and 8 subtitle languages")
    wanted = [ALIASES.get(str(x).strip().lower(), str(x).strip()) for x in languages]
    settings = Settings.model_validate({**store.settings().model_dump(),
                                        "target_languages": wanted, "skip_existing": True})
    relative = find_video(store, root, path)
    spec = {"path": relative, "audio_stream": None, "regenerate": False, "external": True,
            "settings": settings.model_dump()}
    return {"id": store.enqueue("subtitle", spec), "path": relative}


def job_state(store, job_id):
    """Progress of a request made this way; other jobs are not visible."""
    job = store.job(job_id)
    if not job["spec"].get("external"):
        raise KeyError(job_id)
    return {"id": job["id"], "status": job["status"], "stage": job["stage"],
            "progress": job["progress"], "error": job.get("error", ""),
            "languages": sorted(job["outputs"]),
            "files": [str(v).rsplit("/", 1)[-1] for v in job["outputs"].values()]}
