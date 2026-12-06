"""Folder cards on the Library page: their colours and counts, and queuing whole folders.
Synthetic files only; nothing runs and no media file changes."""
import pytest

from test_coverage import setup, snapshot, write  # noqa: F401  (fixture)


def folders(c, path='', **params):
    r = c.get('/api/library/folders', params={'path': path, 'refresh': True, **params})
    assert r.status_code == 200, r.text
    return r.json()


def media(root):
    write(root / 'film' / 'Done' / 'Done.mkv')
    for language in ('en', 'es', 'de'):
        write(root / 'film' / 'Done' / f'Done.{language}.srt', b'x')
    write(root / 'film' / 'Part' / 'Done too.mkv')
    for language in ('en', 'es', 'de'):
        write(root / 'film' / 'Part' / f'Done too.{language}.srt', b'x')
    write(root / 'film' / 'Part' / 'Todo.mkv')
    write(root / 'film' / 'None' / 'New.mkv')


def test_each_folder_gets_a_colour_and_counts(setup):
    c, root, _store = setup
    media(root)
    found = folders(c, 'film')['folders']
    assert {k: v['colour'] for k, v in found.items()} == {
        'film/Done': 'green', 'film/Part': 'blue', 'film/None': 'grey'}
    assert found['film/Part'] == {**found['film/Part'], 'videos': 2, 'videos_done': 1,
                                  'songs': 0, 'songs_done': 0}
    top = folders(c)
    assert top['folders']['film']['videos'] == 4 and top['folders']['music']['songs'] == 4
    assert top['totals']['videos'] == 8 and top['totals']['videos_done'] == 2
    assert top['totals']['songs_done'] == 3 and top['totals']['queued'] == 0


def test_videos_not_looked_inside_yet_are_counted(setup):
    c, root, _store = setup
    media(root)
    assert folders(c, 'film')['folders']['film/None']['unchecked'] == 1


def test_waiting_work_is_yellow_and_a_failure_is_red(setup):
    c, root, store = setup
    media(root)
    job = c.post('/api/jobs', json={'path': 'film/None/New.mkv'}).json()['id']
    assert folders(c, 'film')['folders']['film/None']['colour'] == 'yellow'
    assert folders(c)['totals']['queued'] == 1
    with store.db() as db:
        db.execute("UPDATE jobs SET status='failed' WHERE id=?", (job,))
    found = folders(c, 'film')['folders']
    assert found['film/None']['colour'] == 'red' and found['film/None']['failed'] == 1
    assert folders(c)['folders']['film']['colour'] == 'red'


def test_queuing_folders_first_says_how_much_then_adds_only_what_is_missing(setup):
    c, root, store = setup
    media(root)
    before = snapshot(root)
    ask = lambda **more: c.post('/api/library/folders/queue',
                                json={'paths': ['film', 'music/Album'], **more}).json()
    looked = ask()
    assert looked == {'videos': 2, 'songs': 1, 'already': 0, 'queued': 0, 'left_out': 0}
    assert store.jobs() == []
    done = ask(confirm=True)
    assert done['queued'] == 3 and done['left_out'] == 0
    specs = sorted(j['spec']['path'] for j in store.jobs())
    assert specs == ['film/None/New.mkv', 'film/Part/Todo.mkv', 'music/Album/Nothing.mp3']
    assert all(j['spec']['regenerate'] is False for j in store.jobs())
    again = ask(confirm=True)
    assert again['queued'] == 0 and again['already'] == 3
    assert snapshot(root) == before


def test_a_full_queue_says_how_many_were_left_out(setup, monkeypatch):
    c, root, store = setup
    media(root)
    real, added = store.enqueue, []

    def only_one(kind, spec):
        if added:
            raise ValueError('Queue is full; wait for jobs to finish')
        added.append(spec)
        return real(kind, spec)

    monkeypatch.setattr(store, 'enqueue', only_one)
    done = c.post('/api/library/folders/queue',
                  json={'paths': ['film'], 'confirm': True}).json()
    assert done['queued'] == 1 and done['left_out'] == 1


def test_folder_calls_need_the_sign_in_and_stay_inside_the_library(setup):
    c, root, store = setup
    media(root)
    assert c.post('/api/library/folders/queue', json={'paths': []}).status_code == 422
    nothing = c.post('/api/library/folders/queue',
                     json={'paths': ['../outside', 'film/Don']}).json()
    assert nothing['videos'] == 0 and nothing['songs'] == 0
    assert c.get('/api/library/folders', params={'library': 'nope'}).status_code == 404
    c.post('/api/logout', json={})
    assert c.get('/api/library/folders').status_code == 401


def test_word_timing_for_folders_counts_then_queues_only_what_was_asked(setup):
    c, root, store = setup
    album = root / 'music' / 'Album'   # Plain.mp3 (line-timed), Karaoke and Words (done), Nothing
    write(album / 'Ai.mp3'); write(album / 'Ai.AI.lrc', b'[00:01.00]Hello\n')
    write(album / 'Text.mp3'); write(album / 'Text.txt', b'Hello')
    write(root / 'music' / 'Album' / 'Clip.mkv')
    before = snapshot(root)

    def ask(**more):
        r = c.post('/api/library/folders/words', json={'paths': ['music/Album'], **more})
        assert r.status_code == 200, r.text
        return r.json()

    assert ask() == {'time': 2, 'missing': 1, 'done': 2, 'other': 1, 'already': 0, 'instrumental': 0, 'queued': 0, 'left_out': 0}
    assert store.jobs() == []
    assert ask(confirm=True)['queued'] == 2
    jobs = {j['spec']['path']: j['spec'] for j in store.jobs()}
    assert sorted(jobs) == ['music/Album/Ai.mp3', 'music/Album/Plain.mp3']
    assert all(s['mode'] == 'align' for s in jobs.values())
    # ticking the box afterwards adds only the song with no lyrics
    again = ask(confirm=True, create=True)
    assert again['queued'] == 1 and again['already'] == 2
    new = next(j['spec'] for j in store.jobs() if j['spec']['path'] == 'music/Album/Nothing.mp3')
    assert 'mode' not in new and new['regenerate'] is False and new['settings']['lyrics_words'] is True
    assert snapshot(root) == before


def test_word_timing_for_folders_reports_a_full_queue_and_needs_sign_in(setup, monkeypatch):
    c, root, store = setup

    def full(kind, spec):
        raise ValueError('Queue is full; wait for jobs to finish')

    monkeypatch.setattr(store, 'enqueue', full)
    done = c.post('/api/library/folders/words',
                  json={'paths': ['music/Album'], 'create': True, 'confirm': True}).json()
    assert done['queued'] == 0 and done['left_out'] == 2
    c.post('/api/logout', json={})
    assert c.post('/api/library/folders/words', json={'paths': ['music']}).status_code == 401


def test_instrumental_songs_count_as_done_so_the_folder_turns_green(setup):
    c, root, store = setup
    write(root / 'music' / 'Solo' / 'Sung.flac')
    write(root / 'music' / 'Solo' / 'Sung.lrc', b'[00:01.00]hi\n')
    write(root / 'music' / 'Solo' / 'Quiet.flac')
    assert folders(c, 'music')['folders']['music/Solo']['colour'] == 'blue'
    assert c.post('/api/instrumental', json={'paths': ['music/Solo/Quiet.flac', '../nope.flac'], 'value': True}).json() == {'count': 1}
    album = folders(c, 'music')['folders']['music/Solo']
    assert album['colour'] == 'green' and album['songs_done'] == 2
    listed = {e['name']: e['status'] for e in c.get('/api/music/browse', params={'path': 'music/Solo'}).json()['entries']}
    assert listed['Quiet.flac']['instrumental'] and not listed['Quiet.flac']['lyrics'] and not listed['Sung.flac']['instrumental']
    # nothing is made for it: not by the folder button, and not counted as missing lyrics
    assert c.post('/api/library/folders/queue', json={'paths': ['music/Solo']}).json()['songs'] == 0
    assert c.get('/api/coverage', params={'refresh': True}).json()['instrumental'] == 1
    # real lyrics later win; unmarking turns it back to missing
    c.post('/api/instrumental', json={'paths': ['music/Solo/Quiet.flac'], 'value': False})
    assert folders(c, 'music')['folders']['music/Solo']['colour'] == 'blue'
    assert not (root / 'music' / 'Solo' / 'Quiet.instrumental').exists()   # never a file next to the song


def test_embedded_check_and_audit_preserve_instrumental_mark(setup, monkeypatch):
    from zilcho_subs import embedded, monitor
    c, root, store = setup
    write(root / 'music' / 'Solo' / 'Quiet.flac')
    monkeypatch.setattr(embedded, 'probe_embedded', lambda _p: {'subs': [], 'lyrics': False, 'synced': False, 'error': ''})
    # Audit first sees it as missing lyrics
    monitor.audit_library(store, root, now=1000)
    monitor.audit_library(store, root, now=2000)
    before = c.get('/api/state/audit', params={'kind': 'song'}).json()
    q_before = next(i for i in before['items'] if i['path'] == 'music/Solo/Quiet.flac')
    assert q_before['state'] == 'missing' and q_before['missing'] == ['lyrics']
    # Mark instrumental: /api/embedded/check and /api/state/audit must both keep it instrumental & complete
    assert c.post('/api/instrumental', json={'paths': ['music/Solo/Quiet.flac'], 'value': True}).json() == {'count': 1}
    checked = c.post('/api/embedded/check', json={'paths': ['music/Solo/Quiet.flac'], 'force': True}).json()
    assert checked['statuses']['music/Solo/Quiet.flac']['instrumental'] is True
    after = c.get('/api/state/audit', params={'kind': 'song'}).json()
    q_after = next(i for i in after['items'] if i['path'] == 'music/Solo/Quiet.flac')
    assert q_after['state'] == 'complete' and q_after['missing'] == [] and q_after['status']['instrumental'] is True
    assert c.get('/api/state/audit', params={'state': 'missing', 'kind': 'song', 'paths': 'true'}).json()['paths'] == [
        'music/Album/Nothing.mp3'
    ]


def test_a_folder_glows_purple_when_every_song_is_word_by_word_or_instrumental(setup):
    c, root, _store = setup
    album = root / 'music' / 'Sing'
    write(album / 'A.flac')
    write(album / 'A.lrc', b'[00:01.00]hi\n')
    write(album / 'A.words.lrc', b'[00:01.00]<00:01.00>hi\n')
    write(album / 'B.flac')
    c.post('/api/instrumental', json={'paths': ['music/Sing/B.flac'], 'value': True})
    found = folders(c, 'music')['folders']['music/Sing']
    assert found['colour'] == 'purple' and found['songs'] == 2 and found['songs_full'] == 2
    write(album / 'C.flac')
    write(album / 'C.lrc', b'[00:01.00]plain line\n')                       # lyrics, but not word-by-word
    found = folders(c, 'music')['folders']['music/Sing']
    assert found['colour'] == 'green' and found['songs_done'] == 3 and found['songs_full'] == 2
    write(album / 'C.words.lrc', b'[00:01.00]<00:01.00>plain\n')
    assert folders(c, 'music')['folders']['music/Sing']['colour'] == 'purple'
    write(album / 'D.flac')                                                  # a song with nothing: not done at all
    assert folders(c, 'music')['folders']['music/Sing']['colour'] == 'blue'
