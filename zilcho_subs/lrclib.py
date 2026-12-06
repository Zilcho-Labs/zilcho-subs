"""Looks a song up on LRCLIB (lrclib.net), a free, open lyrics database, before Subs listens to it.

OFF unless "Look for song lyrics online first" is ticked in Settings. When it is on, the only thing
sent is the song's title, artist, album and length, to https://lrclib.net. Nothing else leaves the
machine: no file names, folders, audio or account details. No key or account is needed.

Only lyrics with line times are used (they are saved like any other lyrics). A song LRCLIB lists as
instrumental is marked instrumental. If nothing matches, or the site cannot be reached, the caller
carries on and makes the lyrics itself, so a lookup never makes a job fail.
"""
import json
import logging
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

from . import __version__

HOST = "https://lrclib.net"
TIMEOUT = 15
MAX_BYTES = 2_000_000
DURATION_SLACK = 3.0   # seconds a listing may differ from the file's length
log = logging.getLogger(__name__)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(path, params):
    """GET one LRCLIB page as JSON, or None when there is no answer (not found, offline, error)."""
    url = HOST + path + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={
        "User-Agent": f"Zilcho Subs/{__version__} (+https://github.com/Zilcho-Labs/zilcho-subs)",
        "Accept": "application/json"})
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=TIMEOUT) as response:
            body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            return None
        return json.loads(body.decode("utf-8"))
    except urllib.error.HTTPError as error:
        if error.code != 404:
            log.warning("LRCLIB answered %s", error.code)
        return None
    except (OSError, ValueError) as error:   # offline, timeout, bad answer
        log.warning("LRCLIB could not be reached: %s", error)
        return None


def _norm(text):
    text = unicodedata.normalize("NFKC", str(text or "")).casefold()
    return re.sub(r"[\W_]+", " ", text).strip()


def _usable(hit, duration):
    """A listing that is a dict, is the right length, and has line-timed lyrics or is instrumental."""
    if not isinstance(hit, dict):
        return False
    try:
        if abs(float(hit.get("duration")) - float(duration)) > DURATION_SLACK:
            return False
    except (TypeError, ValueError):
        return False
    return bool(str(hit.get("syncedLyrics") or "").strip()) or hit.get("instrumental") is True


def lookup(meta, duration, get=None):
    """The best LRCLIB listing for a song, or None.

    meta: title, artist and album from the song's tags (title and artist are both needed: a
    guess from a file name would too often fetch the wrong song). duration: the song's seconds.
    Returns {"synced", "instrumental", "title", "artist"}."""
    get = get or fetch
    title, artist, album = (" ".join(str(meta.get(k) or "").split()) for k in ("title", "artist", "album"))
    if not title or not artist or not duration:
        return None
    params = {"track_name": title, "artist_name": artist, "duration": int(round(duration))}
    if album:
        params["album_name"] = album
    hit = get("/api/get", params)
    if not _usable(hit, duration):
        hit = None
        found = get("/api/search", {"track_name": title, "artist_name": artist})
        for candidate in found if isinstance(found, list) else []:
            if (_usable(candidate, duration) and _norm(candidate.get("trackName")) == _norm(title)
                    and _norm(candidate.get("artistName")) == _norm(artist)):
                hit = candidate
                break
    if hit is None:
        return None
    # The site holds some broken characters (lone surrogates); they would stop the file being written.
    synced = str(hit.get("syncedLyrics") or "").encode("utf-8", "replace").decode("utf-8")
    return {"synced": synced, "instrumental": hit.get("instrumental") is True,
            "title": hit.get("trackName") or title, "artist": hit.get("artistName") or artist}
