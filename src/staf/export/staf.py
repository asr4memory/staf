"""Export the stored staf document, unredacted."""

import json

from staf.format.schema import Transcript


def export_to_staf(transcript: Transcript) -> bytes:
    """The staf document as indented JSON, unredacted.

    It contains everything the transcript holds, including the redacted words.
    """
    document = transcript.model_dump()
    return json.dumps(document, ensure_ascii=False, indent=2).encode('utf-8')
