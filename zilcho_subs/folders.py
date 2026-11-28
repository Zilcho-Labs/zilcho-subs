"""Folder cards on the Library page: a colour and counts for each folder, and queuing
everything that is missing inside chosen folders.

Counting is the same walk as Library Status (zilcho_subs.coverage), cached the same way;
the queue and failures are read fresh every time. Nothing here writes to the media folder.
"""
import json

from . import coverage
from .core import ACTIVE

_KINDS = ("subtitle", "lyrics")


def _work(store):
    """(paths with waiting or running work, paths whose latest job failed)."""
    active, latest = set(), {}
    with store.db() as db:
        rows = db.execute("SELECT spec, status, archived FROM jobs WHERE kind IN (?,?) "
                          "ORDER BY created, rowid", _KINDS).fetchall()
    for spec, status, archived in rows:
        path = json.loads(spec).get("path")
        if not path:
            continue
        if status in ACTIVE:
            active.add(path)
        latest[path] = (status, archived)  # a newer job for the file replaces the older
    failed = {path for path, (status, archived) in latest.items()
              if status == "failed" and not archived}
    return active, failed


def _files(data):
    """(path, is a video, complete) for every video and song counted."""
    wanted = set(data["targets"])
    for path, languages in data["_videos"]:
        yield path, True, wanted <= languages
    for path, lyrics, _enhanced, _has_lrc in data["_songs"]:
        yield path, False, bool(lyrics)


def _colour(entry):
    total = entry["videos"] + entry["songs"]
    done = entry["videos_done"] + entry["songs_done"]
    if entry["failed"]:
        return "red"
    if entry["active"]:
        return "yellow"
    if total and done == total:
        return "green"
    return "blue" if done else "grey"


def overview(store, root, path="", library=None, refresh=False):
    """The folders directly under `path`, and totals for the whole collection."""
    summary, data = coverage.report(store, root, refresh=refresh, library=library,
                                    stale_ok=True)
    active, failed = _work(store)
    prefix = path.strip("/") + "/" if path.strip("/") else ""
    folders = {}
    totals = {"videos": 0, "videos_done": 0, "songs": 0, "songs_done": 0, "queued": 0}
    for file, video, done in _files(data):
        kind = "videos" if video else "songs"
        totals[kind] += 1
        totals[kind + "_done"] += done
        totals["queued"] += file in active
        if not file.startswith(prefix) or "/" not in file[len(prefix):]:
            continue
        child = prefix + file[len(prefix):].split("/", 1)[0]
        entry = folders.setdefault(child, {"videos": 0, "videos_done": 0, "songs": 0,
                                           "songs_done": 0, "active": 0, "failed": 0,
                                           "unchecked": 0})
        entry[kind] += 1
        entry[kind + "_done"] += done
        entry["active"] += file in active
        entry["failed"] += file in failed or file in data["_bad"]
        entry["unchecked"] += file in data["_unchecked"]
    for entry in folders.values():
        entry["colour"] = _colour(entry)
    return {"path": path.strip("/"), "folders": folders, "totals": totals,
            "targets": data["targets"], "checked": data["checked"],
            "truncated": data["truncated"], "updating": summary["updating"]}


def queue(store, root, paths, library=None, confirm=False):
    """One ordinary job for each file inside these folders that still misses subtitles (any
    of your languages) or lyrics. Without `confirm` it only counts. Nothing is replaced."""
    _summary, data = coverage.report(store, root, refresh=True, library=library)
    active, _failed = _work(store)
    prefixes = tuple(p.strip("/") + "/" for p in paths if p.strip("/"))
    settings = store.settings().model_dump()
    jobs, already = [], 0
    for file, video, done in _files(data):
        if done or not prefixes or not file.startswith(prefixes):
            continue
        if file in active:
            already += 1
        elif video:
            jobs.append(("subtitle", {"path": file, "audio_stream": None, "regenerate": False,
                                      "settings": settings}))
        else:
            jobs.append(("lyrics", {"path": file, "regenerate": False, "settings": settings}))
    found = {"videos": sum(k == "subtitle" for k, _ in jobs),
             "songs": sum(k == "lyrics" for k, _ in jobs),
             "already": already, "queued": 0, "left_out": 0}
    if not confirm:
        return found
    for number, (kind, spec) in enumerate(jobs):
        try:
            store.enqueue(kind, spec)
        except ValueError as error:
            if "Queue is full" not in str(error):
                raise
            found["left_out"] = len(jobs) - number
            break
        found["queued"] += 1
    return found
