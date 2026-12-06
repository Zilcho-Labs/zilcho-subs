"""Add word timing to lyrics the user already has. Synthetic media, fake speech model."""
import pytest
from fastapi.testclient import TestClient

from zilcho_subs import align
from zilcho_subs.app import create_app
from zilcho_subs.core import Settings, Store
from zilcho_subs.lyrics import process_lyrics

LRC = "[ti:Song]\n[00:10.00] Hello old friend\n[00:14.00]\n[00:20.00] Come again soon\n[00:24.00]\n"


def spread(start, end, text, score=0.9):
    units = align.units(text)
    return [(start + 0.5 + i * 0.5, start + 0.9 + i * 0.5, score) for i in range(len(units))]


class Ears:
    """Times a line when the slice is wide enough for it; records what it was asked."""
    def __init__(self, need=None, heard=()):
        self.need, self.words, self.asked, self.listened = need or {}, list(heard), [], 0

    def align(self, a, b, text):
        self.asked.append((text, a, b))
        wide = b - a >= self.need.get(text, 0)
        return spread(a, b, text, 0.9 if wide else 0.01)

    def heard(self):
        self.listened += 1
        return self.words


def test_words_and_line_times_are_kept():
    text, report = align.time_lyrics(LRC, Ears(), 30)
    assert report == {'timed': 2, 'total': 2, 'crowded': 0}
    lines = text.splitlines()
    assert lines[0] == '[ti:Song]' and '[00:14.00]' in lines and '[00:24.00]' in lines
    assert lines[1].startswith('[00:10.00]<00:10.') and '>Hello <' in lines[1] and '>friend<' in lines[1]


def test_weak_line_gets_wider_slice_before_listening():
    ears = Ears(need={'Come again soon': 5})
    _text, report = align.time_lyrics(LRC, ears, 30)
    assert report['timed'] == 2 and ears.listened == 0
    assert len([x for x in ears.asked if x[0] == 'Come again soon']) == 2


def test_listen_and_match_fills_a_missed_word_and_unmatched_line_stays_plain():
    ears = Ears(need={'Hello old friend': 99, 'Come again soon': 99},
                heard=[(10.5, 'hello'), (11.5, 'friend')])
    text, report = align.time_lyrics(LRC, ears, 30)
    assert report['timed'] == 1 and ears.listened == 1
    assert '[00:10.00]<00:10.50>Hello <00:11.00>old <00:11.50>friend<' in text
    assert '[00:20.00]Come again soon' in text


def test_crowded_lines_are_left_alone_and_counted():
    crowded = ''.join(f'[00:3{i}.00] one two three four five six seven eight\n' for i in range(4))
    text, report = align.time_lyrics(LRC.replace('[00:24.00]\n', '') + crowded, Ears(), 60)
    assert report['crowded'] == 3 and '[00:30.00]one two three' in text
    assert 'other version' in align.summary(report)


def test_offset_tag_moves_the_listening_window_not_the_file_times():
    ears = Ears()
    text, _report = align.time_lyrics('[offset:2000]\n[00:10.00] Hi there\n', ears, 30)
    assert ears.asked[0][1] == pytest.approx(7.8) and '[00:10.00]<00:10.' in text and '[offset:2000]' in text


def test_repeated_timestamps_and_unspaced_languages():
    text, report = align.time_lyrics('[00:20.00][00:10.00]星空\n', Ears(), 30)
    assert report['total'] == 2 and text.index('[00:10.00]') < text.index('[00:20.00]')
    assert '>星<' in text and '星 空' not in text


def test_plain_text_is_not_line_timed():
    with pytest.raises(ValueError, match='line times'):
        align.time_lyrics('just words\n', Ears(), 30)


class Engine:
    def __init__(self, ears): self.ears = ears
    def align_lyrics(self, audio, settings): return self.ears


def run(tmp_path, files, ears=None):
    media = tmp_path / 'media'
    media.mkdir()
    (media / 'Song.flac').write_bytes(b'x')
    for name, text in files.items():
        (media / name).write_text(text, encoding='utf-8')
    store = Store(tmp_path / 'config')
    id = store.enqueue('lyrics', {'path': 'Song.flac', 'mode': 'align', 'settings': Settings().model_dump()})
    probe = lambda _p: {'duration': 30.0, 'format': {}, 'streams': [{'index': 0, 'codec_type': 'audio'}]}
    process_lyrics(store, store.job(id), media, engine=Engine(ears or Ears()), probe_fn=probe,
                   extract_fn=lambda *a: a[2].write_bytes(b''))
    return store.job(id), media, store


def test_job_writes_only_the_word_file(tmp_path):
    job, media, _store = run(tmp_path, {'Song.lrc': LRC})
    assert job['status'] == 'completed' and job['outputs'] == {'words': 'Song.words.lrc'}
    assert sorted(p.name for p in media.iterdir()) == ['Song.flac', 'Song.lrc', 'Song.words.lrc']
    assert (media / 'Song.lrc').read_text(encoding='utf-8') == LRC


@pytest.mark.parametrize('files,words', [
    ({}, 'no line-timed lyrics'),
    ({'Song.lrc': '[00:01.00]<00:01.00>Hi<00:02.00>\n'}, 'already'),
    ({'Song.lrc': LRC, 'Song.words.lrc': 'mine\n'}, 'left alone'),
])
def test_job_skips_without_touching_files(tmp_path, files, words):
    job, media, _store = run(tmp_path, files)
    assert job['status'] == 'skipped' and words in job['stage']
    assert {p.name: p.read_text(encoding='utf-8') for p in media.iterdir() if p.suffix == '.lrc'} == files


def test_job_that_times_nothing_writes_nothing(tmp_path):
    with pytest.raises(ValueError, match='could not time'):
        run(tmp_path, {'Song.lrc': LRC}, Ears(need={'Hello old friend': 99, 'Come again soon': 99}))
    assert not (tmp_path / 'media' / 'Song.words.lrc').exists()


def test_api_queues_align_jobs(tmp_path):
    media = tmp_path / 'media'
    media.mkdir()
    (media / 'Song.flac').write_bytes(b'x')
    app = create_app(tmp_path / 'config', media, 'test-password-123', run_workers=False)
    with TestClient(app) as c:
        c.headers['Origin'] = 'http://testserver'
        assert c.post('/api/login', json={'password': 'test-password-123'}).status_code == 200
        reply = c.post('/api/lyrics/align', json={'paths': ['Song.flac', 'missing.flac']}).json()
        assert reply['count'] == 1 and reply['errors'][0]['path'] == 'missing.flac'
        assert app.state.store.job(reply['ids'][0])['spec']['mode'] == 'align'


def test_a_timed_ai_lrc_is_used_when_the_plain_lrc_has_no_times(tmp_path):
    job, media, _store = run(tmp_path, {'Song.lrc': 'just words\n', 'Song.AI.lrc': LRC})
    assert job['status'] == 'completed' and (media / 'Song.words.lrc').is_file()
