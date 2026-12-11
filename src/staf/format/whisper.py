"""Reading Whisper and WhisperX output with word timestamps."""

from typing import Self
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from staf.format.schema import Transcript, parse_staf_content

# Single source of truth for speaker colours (currently mirrored in the Vue
# store's SPEAKER_COLORS). Once content is born enriched, the frontend should
# read colours from the file instead of re-deriving them.
SPEAKER_COLORS = ['#5b9bd5', '#70ad47', '#ed7d31', '#9b59b6', '#17a589']


def _new_id(prefix: str) -> str:
    return f'{prefix}_{uuid4().hex}'


class _WhisperModel(BaseModel):
    # Strict, so that a boolean or a string is not accepted as a timestamp.
    # Keys the conversion does not read are ignored.
    model_config = ConfigDict(strict=True, extra='ignore')


class _WhisperWord(_WhisperModel):
    word: str
    start: float
    end: float

    @field_validator('word')
    @classmethod
    def _has_text(cls, text: str) -> str:
        if not text.strip():
            raise ValueError('the word has no text')
        return text

    @model_validator(mode='after')
    def _starts_before_it_ends(self) -> Self:
        if self.start > self.end:
            raise ValueError('the word starts after it ends')
        return self


class _WhisperSegment(_WhisperModel):
    start: float
    end: float
    words: list[_WhisperWord] = Field(min_length=1)


class _WhisperInput(_WhisperModel):
    segments: list[_WhisperSegment] = Field(min_length=1)


def from_whisper(content) -> Transcript:
    """Check Whisper or WhisperX output with word timestamps and convert it.

    Only the structure the conversion depends on is checked; other keys are
    ignored. Raises pydantic.ValidationError, which lists every problem found.
    """
    _WhisperInput.model_validate(content)
    return _whisper_to_staf(content)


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
