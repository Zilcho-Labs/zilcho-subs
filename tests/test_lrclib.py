"""Looking lyrics up on LRCLIB: off by default, sends only tags, uses line-timed lyrics, never fails a job.
The network is always faked here."""
import pytest

from zilcho_subs import instrumental, lrclib
from zilcho_subs.core import Settings
from test_lyrics import FakeEngine, INFO, extract_fake, music, run  # noqa: F401  (music is a fixture)

SYNCED = '[00:01.00]Hello darkness\n[00:04.00]my old friend\n'
HIT = {'trackName': 'Test Song', 'artistName': 'Test Band', 'duration': 30, 'instrumental': False, 'syncedLyrics': SYNCED}


@pytest.fixture
def web(monkeypatch):
    calls = []

    def install(answers):
        def fake(path, params):
            calls.append((path, dict(params)))
            return answers.get(path)
        monkeypatch.setattr(lrclib, 'fetch', fake)
        return calls
    return install


def test_it_is_off_by_default():
    assert Settings().lyrics_online is False


def test_off_means_no_lookup_at_all(music, web):
    store, root, _song = music
    calls = web({'/api/get': HIT})
    job = run(store, root, FakeEngine())
    assert calls == [] and job['status'] == 'completed' and job['stage'] == 'Lyrics ready'


def test_found_lyrics_are_saved_without_listening(music, web):
    store, root, _song = music
    calls = web({'/api/get': HIT})
    engine = FakeEngine()
    job = run_online(store, root, engine)
    assert engine.calls == 0 and job['status'] == 'completed' and 'LRCLIB' in job['stage']
    assert calls == [('/api/get', {'track_name': 'Test Song', 'artist_name': 'Test Band', 'duration': 30, 'album_name': 'Album'})]
    lrc = (root / 'music' / 'Song.lrc').read_text(encoding='utf-8')
    assert '[00:01.00]Hello darkness' in lrc and '[00:04.00]my old friend' in lrc
    assert (root / 'music' / 'Song.txt').read_text(encoding='utf-8').startswith('Hello darkness\nmy old friend')
    assert not (root / 'music' / 'Song.words.lrc').exists()   # word timing is its own job
    aligns = [j for j in store.jobs() if j['spec'].get('mode') == 'align']
    assert [j['spec']['path'] for j in aligns] == ['music/Song.flac'] and 'Word timing queued' in job['stage']
    assert set(calls[0][1]) <= {'track_name', 'artist_name', 'album_name', 'duration'}   # only the tags and the length


def run_online(store, root, engine, info=None):
    store.enqueue('lyrics', {'path': 'music/Song.flac', 'settings': {**store.settings().model_dump(), 'lyrics_online': True}})
    job = store.claim()
    from zilcho_subs.lyrics import process_lyrics
    process_lyrics(store, job, root, engine, lambda _p: info or INFO, extract_fake)
    return store.job(job['id'])


def test_without_the_word_by_word_option_no_word_timing_is_queued(music, web):
    store, root, _song = music
    web({'/api/get': HIT})
    store.enqueue('lyrics', {'path': 'music/Song.flac', 'settings': {**store.settings().model_dump(), 'lyrics_online': True, 'lyrics_words': False}})
    job = store.claim()
    from zilcho_subs.lyrics import process_lyrics
    process_lyrics(store, job, root, FakeEngine(), lambda _p: INFO, extract_fake)
    assert not [j for j in store.jobs() if j['spec'].get('mode') == 'align']
    assert 'Add word timing' in store.job(job['id'])['stage']


def test_no_match_falls_back_to_listening(music, web):
    store, root, _song = music
    calls = web({})
    engine = FakeEngine()
    job = run_online(store, root, engine)
    assert engine.calls == 1 and job['stage'] == 'Lyrics ready' and [c[0] for c in calls] == ['/api/get', '/api/search']


def test_a_listing_of_the_wrong_length_is_not_used(music, web):
    store, root, _song = music
    web({'/api/get': {**HIT, 'duration': 245}, '/api/search': [{**HIT, 'duration': 245}]})
    engine = FakeEngine()
    run_online(store, root, engine)
    assert engine.calls == 1


def test_search_needs_the_same_song_and_artist(music, web):
    store, root, _song = music
    web({'/api/search': [{**HIT, 'artistName': 'Someone Else'}, {**HIT, 'trackName': 'test  song!', 'artistName': 'TEST BAND'}]})
    engine = FakeEngine()
    job = run_online(store, root, engine)
    assert engine.calls == 0 and 'LRCLIB' in job['stage']


def test_untimed_lyrics_are_not_used(music, web):
    store, root, _song = music
    web({'/api/get': {**HIT, 'syncedLyrics': None, 'plainLyrics': 'just words'}})
    engine = FakeEngine()
    run_online(store, root, engine)
    assert engine.calls == 1


def test_a_listed_instrumental_is_marked_and_nothing_is_written(music, web):
    store, root, _song = music
    web({'/api/get': {**HIT, 'syncedLyrics': None, 'instrumental': True}})
    engine = FakeEngine()
    job = run_online(store, root, engine)
    assert engine.calls == 0 and job['status'] == 'completed' and 'instrumental' in job['stage']
    assert instrumental.snapshot(store) == {'music/Song.flac'} and not list((root / 'music').glob('Song.*lrc'))


def test_a_song_without_title_and_artist_is_never_looked_up(music, web):
    store, root, _song = music
    calls = web({'/api/get': HIT})
    engine = FakeEngine()
    run_online(store, root, engine, info={'duration': 30.0, 'format': {'tags': {'TITLE': 'Only a title'}}, 'streams': INFO['streams']})
    assert calls == [] and engine.calls == 1


def test_an_unreachable_site_never_fails_the_job(monkeypatch):
    import urllib.request

    def boom(*_a, **_k):
        raise OSError('offline')
    monkeypatch.setattr(urllib.request.OpenerDirector, 'open', boom)
    assert lrclib.fetch('/api/get', {'track_name': 'x'}) is None


def test_requests_go_only_to_lrclib_without_following_redirects():
    assert lrclib.HOST == 'https://lrclib.net'
    assert lrclib._NoRedirect().redirect_request(None, None, 302, 'Found', {}, 'https://elsewhere.example/') is None


def test_broken_characters_from_the_site_do_not_stop_the_file_being_written(music, web):
    store, root, _song = music
    web({'/api/get': {**HIT, 'syncedLyrics': '[00:01.00]Fine line\n[00:04.00]Broken \udc90 character\n'}})
    engine = FakeEngine()
    job = run_online(store, root, engine)
    assert engine.calls == 0 and job['status'] == 'completed'
    assert 'Fine line' in (root / 'music' / 'Song.lrc').read_text(encoding='utf-8')
