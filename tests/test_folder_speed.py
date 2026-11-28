"""Folder colours show at once from the last count, which is renewed in the background."""
import threading
import time

import pytest

from test_coverage import setup, write  # noqa: F401  (fixture)

from zilcho_subs import coverage


@pytest.fixture(autouse=True)
def fresh_cache():
    coverage._cache.clear()
    yield
    coverage._cache.clear()


def age(seconds):
    for saved in coverage._cache.values():
        saved['checked'] -= seconds


def folders(c, **params):
    return c.get('/api/library/folders', params=params).json()


def settled(c, wait=5):
    end = time.time() + wait
    while time.time() < end:
        found = folders(c)
        if not found['updating']:
            return found
        time.sleep(0.02)
    raise AssertionError('still counting')


def test_an_old_count_is_shown_at_once_and_renewed_behind_it(setup, monkeypatch):
    c, root, _store = setup
    assert folders(c)['updating'] is False and folders(c)['totals']['videos'] == 4
    write(root / 'tv' / 'Show' / 'E.mkv')
    age(coverage.CACHE_SECONDS + 1)
    real, counting, release = coverage.scan, threading.Event(), threading.Event()

    def slow(*args):
        counting.set()
        assert release.wait(5)
        return real(*args)

    monkeypatch.setattr(coverage, 'scan', slow)
    first = folders(c)  # does not wait for the slow count
    assert first['updating'] is True and first['totals']['videos'] == 4
    assert counting.wait(5)
    assert folders(c)['updating'] is True  # and only one count runs
    release.set()
    assert settled(c)['totals']['videos'] == 5


def test_check_library_still_counts_now(setup):
    c, root, _store = setup
    folders(c)
    write(root / 'tv' / 'Show' / 'E.mkv')
    found = folders(c, refresh=True)
    assert found['updating'] is False and found['totals']['videos'] == 5


def test_a_count_made_earlier_is_kept_while_other_views_are_counted(setup):
    c, _root, store = setup
    coverage.report(store, c.app.state.store.config.parent / 'media')
    age(coverage.CACHE_SECONDS * 10)
    assert coverage._cache  # an old count stays available to show


def test_start_up_counts_ahead(setup):
    c, root, store = setup
    coverage.warm(store, root)
    assert coverage._cache
    real = coverage.scan
    coverage.scan = lambda *a: pytest.fail('counted again')
    try:
        assert folders(c)['totals']['videos'] == 4
    finally:
        coverage.scan = real
