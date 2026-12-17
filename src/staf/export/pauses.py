"""Pauses in a transcript, written into the segment texts as markers."""

from collections.abc import Callable

from staf.export import view
from staf.export.words import REDACTION_MARKER, item_text
from staf.format.schema import Transcript


def segment_texts(
    transcript: Transcript,
    *,
    pause_marker: Callable[[float], str] | None,
    redaction_marker: str = REDACTION_MARKER,
) -> list[str]:
    """The text of each segment, with a pause marker at the position of each
    pause of view.items_with_pauses.

    The marker, pause_marker(duration), follows the item before the pause, so a
    pause between segments is marked at the end of the preceding one. Without
    pause_marker, no pause is marked.
    """
    texts: list[list[str]] = [[] for _ in transcript.segments]

    for index, entries in enumerate(view.items_with_pauses(transcript)):
        for entry in entries:
            if not isinstance(entry, view.Pause):
                texts[index].append(item_text(entry, redaction_marker=redaction_marker))
            elif pause_marker is not None:
                # Before the segment's first item, the pause lies between this
                # segment and the previous one.
                target = index if texts[index] else index - 1
                texts[target].append(pause_marker(entry.duration))

    return [' '.join(words) for words in texts]


def whole_seconds_marker(seconds: float) -> str:
    """<pN>, N being the pause in whole seconds, rounded down."""
    return f'<p{int(seconds)}>'
