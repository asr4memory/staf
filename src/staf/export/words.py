"""The text an exporter writes for a word, a view item and a segment."""

from staf.export import view
from staf.format.schema import Segment, Word

REDACTION_MARKER = '[redacted]'


def word_text(word: Word) -> str:
    """The stored word as it is exported: the marker when it is redacted.

    One marker per word, for the formats that keep each word with its own
    timings.
    """
    if word.redactionId is not None:
        return REDACTION_MARKER

    return word.word


def item_text(item: view.Item, *, redaction_marker: str = REDACTION_MARKER) -> str:
    """The view item as it is exported: one marker for a whole redaction."""
    if isinstance(item, view.Redaction):
        return redaction_marker

    return item.text


def segment_text(segment: Segment) -> str:
    """The segment's items joined with a single space, so a run of words of
    one redaction is one marker."""
    # The word tokens carry their trailing punctuation, so a plain join
    # reproduces the original spacing.
    return ' '.join(item_text(item) for item in view.items(segment))
