"""The transcript as the exports see it: derived on every export, never stored.

A run of redacted words is one Redaction, and pauses are found between items.
"""

from dataclasses import dataclass, replace

from staf.format.schema import Segment, Transcript

PAUSE_THRESHOLD = 2.0


@dataclass(frozen=True)
class Word:
    """A word that is not redacted."""

    text: str
    id: str
    start: float
    end: float


@dataclass(frozen=True)
class Redaction:
    """A run of consecutive words of one redaction, as one item."""

    id: str
    first_word_id: str
    # The start of the first word and the end of the last word.
    start: float
    end: float


@dataclass(frozen=True)
class Pause:
    """The silence between two items: from the end of the earlier one to the
    start of the later one."""

    start: float
    end: float

    @property
    def duration(self) -> float:
        return self.end - self.start


Item = Word | Redaction


def items(segment: Segment) -> list[Item]:
    """The segment's words, with each run of redacted words as one Redaction."""
    result: list[Item] = []
    for word in segment.words:
        previous = result[-1] if result else None
        if word.redactionId is None:
            result.append(Word(word.word, word.id, word.start, word.end))
        elif isinstance(previous, Redaction) and previous.id == word.redactionId:
            result[-1] = replace(previous, end=word.end)
        else:
            result.append(Redaction(word.redactionId, word.id, word.start, word.end))

    return result


def items_with_pauses(transcript: Transcript) -> list[list[Item | Pause]]:
    """items() for every segment, with a Pause wherever the gap between two
    consecutive items is at least PAUSE_THRESHOLD, also between segments.

    A pause between two segments is the first entry of the later one. A gap
    within a redaction is not a pause, because the redaction is one item.
    """
    result = []
    previous: Item | None = None
    for segment in transcript.segments:
        entries: list[Item | Pause] = []
        for item in items(segment):
            if previous is not None:
                pause = Pause(previous.end, item.start)
                if pause.duration >= PAUSE_THRESHOLD:
                    entries.append(pause)
            entries.append(item)
            previous = item
        result.append(entries)

    return result
