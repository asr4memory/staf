"""Reading Whisper and WhisperX output with word timestamps."""

from uuid import uuid4

from staf.format.schema import Transcript, parse_staf_content

# Single source of truth for speaker colours (currently mirrored in the Vue
# store's SPEAKER_COLORS). Once content is born enriched, the frontend should
# read colours from the file instead of re-deriving them.
SPEAKER_COLORS = ['#5b9bd5', '#70ad47', '#ed7d31', '#9b59b6', '#17a589']


def _new_id(prefix: str) -> str:
    return f'{prefix}_{uuid4().hex}'


_MESSAGES = {
    'not-an-object': 'The transcript must be a JSON object.',
    'no-segments': 'The transcript must contain a non-empty list of segments.',
    'segment-not-an-object': 'Segment {segment} must be a JSON object.',
    'segment-timestamps': (
        'Segment {segment} must have numeric start and end timestamps.'
    ),
    'no-words': 'Segment {segment} must contain a non-empty list of words.',
    'word-not-an-object': 'Word {word} in segment {segment} must be a JSON object.',
    'word-text': 'Word {word} in segment {segment} must have text.',
    'word-timestamps': (
        'Word {word} in segment {segment} must have numeric start and end '
        'timestamps. Word-timestamped Whisper/WhisperX output is required.'
    ),
    'word-start-after-end': (
        'Word {word} in segment {segment} must not start after it ends.'
    ),
}


class WhisperInputError(ValueError):
    """Whisper input that cannot be read. ``code`` names the problem,
    ``segment`` and ``word`` give its 1-based position where it has one."""

    def __init__(
        self, code: str, *, segment: int | None = None, word: int | None = None
    ):
        self.code = code
        self.segment = segment
        self.word = word
        super().__init__(_MESSAGES[code].format(segment=segment, word=word))


def from_whisper(content) -> Transcript:
    """Check Whisper or WhisperX output with word timestamps and convert it.

    Only the structure the conversion depends on is checked; other keys are
    ignored. Raises WhisperInputError for the first problem found.
    """
    _check(content)
    return _whisper_to_staf(content)


def _check(content) -> None:
    if not isinstance(content, dict):
        raise WhisperInputError('not-an-object')

    segments = content.get('segments')
    if not isinstance(segments, list) or not segments:
        raise WhisperInputError('no-segments')

    for segment_number, segment in enumerate(segments, start=1):
        if not isinstance(segment, dict):
            raise WhisperInputError('segment-not-an-object', segment=segment_number)
        if not _is_timestamp(segment.get('start')) or not _is_timestamp(
            segment.get('end')
        ):
            raise WhisperInputError('segment-timestamps', segment=segment_number)

        words = segment.get('words')
        if not isinstance(words, list) or not words:
            raise WhisperInputError('no-words', segment=segment_number)

        for word_number, word in enumerate(words, start=1):
            position = {'segment': segment_number, 'word': word_number}
            if not isinstance(word, dict):
                raise WhisperInputError('word-not-an-object', **position)
            text = word.get('word')
            if not isinstance(text, str) or not text.strip():
                raise WhisperInputError('word-text', **position)
            if not _is_timestamp(word.get('start')) or not _is_timestamp(
                word.get('end')
            ):
                raise WhisperInputError('word-timestamps', **position)
            if word['start'] > word['end']:
                raise WhisperInputError('word-start-after-end', **position)


def _is_timestamp(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _optional_string(value) -> str | None:
    """Read an optional top-level string of the whisper input. Anything that is
    not a string is treated as unknown, and so is a value that is empty once
    stripped: the staf format records an unknown value as None only."""
    if not isinstance(value, str):
        return None
    return value.strip() or None


def _whisper_to_staf(whisper: dict) -> Transcript:
    # Distinct, non-empty speaker names from segments and words, sorted so the
    # colour assignment is stable (mirrors the frontend get_all_speakers).
    names = sorted(
        {
            name
            for segment in whisper['segments']
            for raw in [
                segment.get('speaker'),
                *(word.get('speaker') for word in segment['words']),
            ]
            if (name := (raw or '').strip())
        }
    )
    speakers = [
        {
            'id': _new_id('spk'),
            'name': name,
            'color': SPEAKER_COLORS[index % len(SPEAKER_COLORS)],
        }
        for index, name in enumerate(names)
    ]
    name_to_id = {speaker['name']: speaker['id'] for speaker in speakers}

    def speaker_id(raw):
        return name_to_id.get((raw or '').strip())

    segments = []
    for segment in whisper['segments']:
        segment_speaker = speaker_id(segment.get('speaker'))
        segments.append(
            {
                'id': _new_id('seg'),
                'start': segment['start'],
                'end': segment['end'],
                'speakerId': segment_speaker,
                'words': [
                    {
                        'id': _new_id('wrd'),
                        'start': word['start'],
                        'end': word['end'],
                        'word': word['word'],
                        # Whisper-plain words carry no score; whisperX does.
                        'score': word.get('score', 1.0),
                        # Words inherit the segment speaker when unlabelled.
                        'speakerId': speaker_id(word.get('speaker')) or segment_speaker,
                        # Linked to a mention later by the NER service.
                        'mentionId': None,
                        # Whisper input never carries redactions; the editor
                        # links a word to one.
                        'redactionId': None,
                    }
                    for word in segment['words']
                ],
            }
        )

    # Both whisperX output and a manual whisper paste carry a top-level
    # language. The model name is not part of whisperX's own output; a producer
    # that knows which model it ran puts it on the top level of the input.
    language = _optional_string(whisper.get('language'))
    model = _optional_string(whisper.get('model'))

    result = {
        'format': 'staf',
        'version': 1,
        'language': language,
        'model': model,
        'speakers': speakers,
        'entities': {},
        'redactions': {},
        'segments': segments,
    }
    # The oracle: the transform is correct iff its output conforms.
    return parse_staf_content(result)
