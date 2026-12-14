"""Export as plain text: one line per paragraph, an empty line per gap."""

from staf.export.document import Layout, build_document
from staf.format.schema import Transcript


def export_to_txt(transcript: Transcript, *, title: str, layout: Layout) -> bytes:
    """Plain text: the title, then one line per paragraph, with an empty line
    before each block.

    layout is segments, turns or text, as described in staf.export.
    """
    document = build_document(transcript, title=title, layout=layout)
    lines = [document.title]
    for block in document.blocks:
        lines.append('')
        lines.extend(''.join(span.text for span in paragraph) for paragraph in block)

    return ('\n'.join(lines) + '\n').encode('utf-8')
