"""Songs with no singing. A song the lyrics job listened to and found nothing sung in (or one
you mark yourself) is remembered here, so it counts as done and folders can turn green.

The note is kept in Zilcho Subs' own settings folder: nothing is written next to your music.
A song that later gets real lyrics simply stops showing as instrumental.
"""
import time


def snapshot(store):
    """Every instrumental song's path."""
    with store.db() as db:
        return {row["path"] for row in db.execute("SELECT path FROM instrumental")}


def is_marked(store, path):
    """True if this song is marked instrumental."""
    with store.db() as db:
        return db.execute("SELECT 1 FROM instrumental WHERE path=?", (path,)).fetchone() is not None


def _changed():
    from . import coverage   # the folder colours count this
    coverage.clear_cache()


def mark(store, path, source="auto"):
    with store.db() as db:
        db.execute("INSERT OR REPLACE INTO instrumental(path, source, marked) VALUES(?,?,?)", (path, source, time.time()))
    _changed()


def unmark(store, path):
    with store.db() as db:
        db.execute("DELETE FROM instrumental WHERE path=?", (path,))
    _changed()
