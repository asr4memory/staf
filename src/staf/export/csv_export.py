"""Export as CSV: one row per segment, for a spreadsheet.

The module is not named csv.py, so that it cannot shadow the standard
library's csv module.
"""

import csv
import io

from staf.export.speakers import speaker_labels_by_id
from staf.export.words import segment_text
from staf.format.schema import Transcript


def export_to_csv(transcript: Transcript) -> bytes:
    """CSV with a header row and one row per segment.

    The columns are index (counting from 1), start and end in seconds with
    three decimal places, speaker and text. The speaker cell is empty for a
    segment without a speaker. The dialect is RFC 4180, with CRLF line endings.
    """
    speaker_labels = speaker_labels_by_id(transcript)

    # The default dialect is RFC 4180, with \r\n line endings.
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(['index', 'start', 'end', 'speaker', 'text'])

    for index, segment in enumerate(transcript.segments, start=1):
        speaker = (
            speaker_labels[segment.speakerId] if segment.speakerId is not None else ''
        )
        writer.writerow(
            [
                index,
                f'{segment.start:.3f}',
                f'{segment.end:.3f}',
                speaker,
                segment_text(segment),
            ]
        )

    return output.getvalue().encode('utf-8')
