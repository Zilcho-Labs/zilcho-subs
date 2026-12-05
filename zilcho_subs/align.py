"""Add word timing to line-timed lyrics a song already has ("keep my words").

The words and line times come from the user's file and are never changed; only a
time before each word is added, in Song.words.lrc. Each line is tried against its
own stretch of audio, then wider stretches, then matched to what the speech model
hears. A line that still doesn't fit stays line-timed.
"""
import difflib
import re

SAMPLE_RATE = 16000
PADS = (0.2, 1.0, 2.5)   # extra seconds around a line, tried in this order
MIN_SCORE = 0.15         # mean model confidence for a line's words
MAX_SQUASHED = 0.34      # share of words given (almost) no time before the line is doubted
MATCH_SHARE = 0.6        # listen-and-match: share of a line's words that must be heard
CROWDED_RATE = 6.0       # words per second nobody sings
CROWDED_LINES = 3        # this many crowded lines: the file may be another version's
MAX_WINDOW = 28.0        # the speech model reads at most 30 s at once

_STAMP = re.compile(r"^\[(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?\]")
_OFFSET = re.compile(r"^\[offset:\s*([+-]?\d{1,7})\s*\]$", re.I)
_WORD_TAG = re.compile(r"<\d{1,3}:\d{2}(?:[.:]\d{1,3})?>")
_CJK = "぀-ヿ㐀-鿿豈-﫿"
_UNIT = re.compile(rf"([{_CJK}]|[^\s{_CJK}]+)(\s*)")


def units(text):
    """The pieces that light up one at a time: words, or single characters in unspaced scripts."""
    return [m[1] for m in _UNIT.finditer(text)]


def has_word_times(content):
    return bool(_WORD_TAG.search(content))


def read(content):
    """Returns (header tag lines, [(seconds, text)] in time order, offset in seconds)."""
    header, rows, offset = [], [], 0.0
    for raw in content.replace('\r\n', '\n').split('\n'):
        line = raw.strip()
        stamps = []
        while match := _STAMP.match(line):
            minutes, secs, fraction = match.groups()
            stamps.append(int(minutes) * 60 + int(secs) + (int(fraction) / 10 ** len(fraction) if fraction else 0))
            line = line[match.end():].lstrip()
        if stamps:
            rows.extend((at, line) for at in stamps)
        elif line.startswith('[') and line.endswith(']'):
            header.append(line)
            if found := _OFFSET.match(line):
                offset = int(found[1]) / 1000
    return header, sorted(rows, key=lambda row: row[0]), offset


def stamp(seconds):
    hundredths = max(0, round(seconds * 100))
    return f'{hundredths // 6000:02}:{hundredths % 6000 // 100:02}.{hundredths % 100:02}'


def _fits(timed, start, end):
    if not timed:
        return False
    score = sum(t[2] for t in timed) / len(timed)
    squashed = sum(t[1] - t[0] < 0.03 for t in timed) / len(timed)
    return score >= MIN_SCORE and squashed <= MAX_SQUASHED and timed[0][0] >= start - 1.0 and timed[-1][0] <= end + 0.5


def _norm(word):
    return re.sub(r"[^\w]", '', word.lower().replace("in'", 'ing'))


def _match(pieces, heard, start, end):
    """[(start, end)] for each piece, borrowed from what was heard, or None."""
    near = [(at, _norm(word)) for at, word in heard if start - 1.0 <= at <= end + 0.5 and _norm(word)]
    times = [None] * len(pieces)
    matcher = difflib.SequenceMatcher(None, [_norm(p) for p in pieces], [w for _at, w in near], autojunk=False)
    for block in matcher.get_matching_blocks():
        for k in range(block.size):
            times[block.a + k] = near[block.b + k][0]
    found = sum(t is not None for t in times)
    if found < 2 or found < MATCH_SHARE * len(pieces):
        return None
    # A missed word is placed between its neighbours.
    known = [(-1, start)] + [(i, t) for i, t in enumerate(times) if t is not None] + [(len(pieces), end)]
    for (i, a), (j, b) in zip(known, known[1:]):
        for k in range(i + 1, j):
            times[k] = a + (b - a) * (k - i) / (j - i)
    return list(zip(times, times[1:] + [max(end, times[-1])]))


def _render(text, times, start, end):
    """Puts a time before each piece without changing a character of the line."""
    out, last, previous = [], 0, start
    for match, (at, _until) in zip(_UNIT.finditer(text), times):
        previous = min(max(previous, at), end)
        out.append(text[last:match.start()] + f'<{stamp(previous)}>')
        last = match.start()
    final = max(previous, min(times[-1][1], end))
    return ''.join(out) + text[last:] + f'<{stamp(final)}>'


def time_lyrics(content, ears, duration, progress=lambda _share: None):
    """Returns (word-timed LRC text, {'timed', 'total', 'crowded'}).

    ears.align(start, end, text) -> [(start, end, score)] per unit of text, or None.
    ears.heard() -> [(start, word)] for the whole song (only asked for if needed).
    Times given to and taken from ears are audio seconds; the file's are lyric seconds.
    """
    header, rows, offset = read(content)
    if not any(text for _at, text in rows):
        raise ValueError('These lyrics have no line times to work from')
    lines = []
    for i, (at, text) in enumerate(rows):
        following = rows[i + 1][0] - offset if i + 1 < len(rows) else None
        start = max(0.0, at - offset)
        end = following if following is not None else min(duration, start + 8)
        pieces = units(text)
        spaced = len(text.split())
        crowded = spaced > 2 and spaced / max(end - start, 0.01) > CROWDED_RATE
        lines.append({'at': at, 'text': text, 'start': start, 'end': max(start, end), 'pieces': pieces,
                      'crowded': crowded, 'times': None})
    singable = [line for line in lines if line['pieces']]
    for i, line in enumerate(singable):
        progress(0.8 * i / len(singable))
        if line['crowded'] or line['start'] >= duration:
            continue
        for pad in PADS:
            a = max(0.0, line['start'] - pad)
            b = min(duration, line['end'] + pad + 0.1, a + MAX_WINDOW)
            timed = ears.align(a, b, line['text'])
            if timed and len(timed) == len(line['pieces']) and _fits(timed, line['start'], line['end']):
                line['times'] = [(t[0], t[1]) for t in timed]
                break
    weak = [line for line in singable if not line['times'] and not line['crowded']]
    if weak:
        progress(0.8)
        heard = ears.heard()
        for line in weak:
            line['times'] = _match(line['pieces'], heard, line['start'], line['end'])
    out = list(header)
    for line in lines:
        body = line['text']
        if line['times']:
            shifted = [(a + offset, b + offset) for a, b in line['times']]
            body = _render(body, shifted, line['at'], line['end'] + offset)
        out.append(f"[{stamp(line['at'])}]{body}")
    report = {'timed': sum(bool(line['times']) for line in singable), 'total': len(singable),
              'crowded': sum(line['crowded'] for line in singable)}
    return '\n'.join(out) + '\n', report


def summary(report):
    text = f"Word timing added to {report['timed']} of {report['total']} lines"
    if report['crowded'] >= CROWDED_LINES:
        text += (f". Warning: {report['crowded']} lines are packed too close to be sung; "
                 "this lyric file may be for the other version of the song")
    return text


class WhisperEars:
    """The downloaded speech model, on the processor, listening to one song."""

    def __init__(self, model, audio, language='auto', offset=0.0):
        from faster_whisper.tokenizer import Tokenizer
        self.model, self.audio, self.offset = model, audio, offset
        if language == 'auto':
            middle = max(0, len(audio) // 2 - 15 * SAMPLE_RATE)
            language = model.detect_language(audio=audio[middle:middle + 30 * SAMPLE_RATE])[0]
        self.language = language
        self.tokenizer = Tokenizer(model.hf_tokenizer, model.model.is_multilingual, task='transcribe', language=language)

    def align(self, start, end, text):
        # Uses faster-whisper internals (pinned version): times known words instead of guessing them.
        from faster_whisper.audio import pad_or_trim
        chunk = self.audio[max(0, int((start - self.offset) * SAMPLE_RATE)):max(0, int((end - self.offset) * SAMPLE_RATE))]
        if len(chunk) < SAMPLE_RATE // 5:
            return None
        features = self.model.feature_extractor(chunk)
        encoded = self.model.encode(pad_or_trim(features))
        words = self.model.find_alignment(self.tokenizer, [self.tokenizer.encode(' ' + text)], encoded,
                                          min(features.shape[-1], 3000))[0]
        base = max(start, self.offset)
        chars = [(c, float(w['start']), float(w['end']), float(w['probability']))
                 for w in words for c in w['word'] if not c.isspace()]
        if ''.join(c[0] for c in chars) != ''.join(text.split()):
            return None
        result, at = [], 0
        for piece in units(text):
            part = chars[at:at + len(piece)]
            at += len(piece)
            result.append((base + part[0][1], base + part[-1][2], sum(c[3] for c in part) / len(part)))
        return result

    def heard(self):
        segments, _info = self.model.transcribe(self.audio, language=self.language, task='transcribe',
                                                word_timestamps=True, vad_filter=False,
                                                condition_on_previous_text=False, beam_size=5,
                                                hallucination_silence_threshold=2.0)
        return [(float(w.start) + self.offset, w.word.strip()) for s in segments for w in (s.words or [])]
