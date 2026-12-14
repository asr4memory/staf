"""Reading Whisper and WhisperX output with word timestamps."""

from typing import Annotated, Self
from uuid import uuid4

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from staf.format.schema import Transcript, parse_staf_content

# Single source of truth for speaker colours (currently mirrored in the Vue
# store's SPEAKER_COLORS). Once content is born enriched, the frontend should
# read colours from the file instead of re-deriving them.
SPEAKER_COLORS = ['#5b9bd5', '#70ad47', '#ed7d31', '#9b59b6', '#17a589']


def _new_id(prefix: str) -> str:
    return f'{prefix}_{uuid4().hex}'


def _blank_to_none(name: str | None) -> str | None:
    return None if name is None else name.strip() or None


# A speaker label of whisperX's diarization. Missing, null and blank all mean
# that the speaker is unknown, and are None after validation.
_SpeakerName = Annotated[str | None, AfterValidator(_blank_to_none)]


class _WhisperModel(BaseModel):
    # Strict, so that a boolean or a string is not accepted as a timestamp.
    # Keys the conversion does not read are ignored.
    model_config = ConfigDict(strict=True, extra='ignore')


class _WhisperWord(_WhisperModel):
    word: str
    start: float
    end: float
    # whisperX adds a score, and a speaker after diarization; Whisper does not.
    score: float = Field(default=1.0, ge=0, le=1)
    speaker: _SpeakerName = None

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
    speaker: _SpeakerName = None
    words: list[_WhisperWord] = Field(min_length=1)


class _WhisperInput(_WhisperModel):
    segments: list[_WhisperSegment] = Field(min_length=1)
    # Both whisperX output and a manual whisper paste carry a top-level
    # language. The model name is not part of whisperX's own output; a producer
    # that knows which model it ran puts it on the top level of the input.
    language: str | None = None
    model: str | None = None

    @field_validator('language', 'model', mode='before')
    @classmethod
    def _optional_string(cls, value: object) -> str | None:
        """Unlike the structure, these are read leniently: anything that is not
        a string is treated as unknown, and so is a value that is empty once
        stripped. The staf format records an unknown value as None only."""
        if not isinstance(value, str):
            return None
        return value.strip() or None


def from_whisper(content) -> Transcript:
    """Check Whisper or WhisperX output with word timestamps and convert it.

    Only the structure the conversion depends on is checked; other keys are
    ignored. Raises pydantic.ValidationError, which lists every problem found.
    """
    return _whisper_to_staf(_WhisperInput.model_validate(content))


def _whisper_to_staf(whisper: _WhisperInput) -> Transcript:
    # Distinct speaker names from segments and words, sorted so the colour
    # assignment is stable (mirrors the frontend get_all_speakers).
    names = sorted(
        {
            name
            for segment in whisper.segments
            for name in [segment.speaker, *(word.speaker for word in segment.words)]
            if name is not None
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

    def speaker_id(name: str | None) -> str | None:
        return None if name is None else name_to_id[name]

    segments = []
    for segment in whisper.segments:
        segment_speaker = speaker_id(segment.speaker)
        segments.append(
            {
                'id': _new_id('seg'),
                'start': segment.start,
                'end': segment.end,
                'speakerId': segment_speaker,
                'words': [
                    {
                        'id': _new_id('wrd'),
                        'start': word.start,
                        'end': word.end,
                        'word': word.word,
                        'score': word.score,
                        # Words inherit the segment speaker when unlabelled.
                        'speakerId': speaker_id(word.speaker) or segment_speaker,
                        # Linked to a mention later by the NER service.
                        'mentionId': None,
                        # Whisper input never carries redactions; the editor
                        # links a word to one.
                        'redactionId': None,
                    }
                    for word in segment.words
                ],
            }
        )

    result = {
        'format': 'staf',
        'version': 1,
        'language': whisper.language,
        'model': whisper.model,
        'speakers': speakers,
        'entities': {},
        'redactions': {},
        'segments': segments,
    }
    # The oracle: the transform is correct iff its output conforms.
    return parse_staf_content(result)
