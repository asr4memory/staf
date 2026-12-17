"""Export as plain text: one line per paragraph, an empty line between blocks."""

from staf.export.document import Layout, build_document
from staf.format.schema import Transcript


def export_to_txt(transcript: Transcript, *, layout: Layout) -> bytes:
    """Plain text: one line per paragraph, with an empty line between blocks.

    layout is segments, turns or text, as described in staf.export.
    """
    document = build_document(transcript, layout=layout)
    blocks = [
        ''.join(''.join(span.text for span in paragraph) + '\n' for paragraph in block)
        for block in document.blocks
    ]

    return '\n'.join(blocks).encode('utf-8')
