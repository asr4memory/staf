"""Export as OpenDocument text, for a word processor."""

from staf.export.document import Layout, build_document
from staf.export.opendocument import text_document
from staf.format.schema import Transcript


def export_to_odt(transcript: Transcript, *, layout: Layout) -> bytes:
    """OpenDocument text for a word processor.

    layout is segments, turns or text, as described in staf.export.
    """
    return text_document(build_document(transcript, layout=layout))
