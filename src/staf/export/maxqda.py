"""Export for the import into MAXQDA: tab-separated lines with a timestamp.

Each line holds the start as H:MM:SS.t, the speaker followed by a colon unless
the layout leaves speakers out, and the text. The file has no header. Pauses
are always written into the text as [Pause 2,3 s] markers.
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from staf.export.pauses import segment_texts
from staf.export.speakers import speaker_labels_by_id
from staf.export.timecode import hmmsst
from staf.export.turns import speaker_turns
from staf.format.schema import Transcript

NO_SPEAKER = '[no speaker]'


def export_to_maxqda(
    transcript: Transcript,
    *,
    layout: Literal['segments', 'turns', 'segments-without-speakers'],
) -> bytes:
    """Tab-separated lines for the import into MAXQDA, without a header.

    Each line holds the start time as H:MM:SS.t, the speaker followed by a
    colon, and the text. Pauses are written into the text as markers such as
    [Pause 2,3 s].

    layout is segments for one line per segment, turns for one line per run
    of consecutive segments of the same speaker, or segments-without-speakers
    for one line per segment without the speaker column.
    """
    speaker_labels = speaker_labels_by_id(transcript)
    texts = segment_texts(transcript, pause_marker=_pause_marker)

    def speaker(speaker_id: str | None) -> str:
        name = NO_SPEAKER if speaker_id is None else speaker_labels[speaker_id]
        return f'{name}:'

    if layout == 'turns':
        lines = [
            [
                hmmsst(turn.start),
                speaker(turn.speaker.id if turn.speaker is not None else None),
                turn.text,
            ]
            for turn in speaker_turns(transcript, texts=texts)
        ]
    elif layout == 'segments':
        lines = [
            [hmmsst(segment.start), speaker(segment.speakerId), text]
            for segment, text in zip(transcript.segments, texts, strict=True)
        ]
    elif layout == 'segments-without-speakers':
        lines = [
            [hmmsst(segment.start), text]
            for segment, text in zip(transcript.segments, texts, strict=True)
        ]
    else:
        raise ValueError(f'unknown layout: {layout!r}')

    return ''.join('\t'.join(line) + '\n' for line in lines).encode('utf-8')


def _pause_marker(seconds: float) -> str:
    """[Pause 2,3 s]: the pause in seconds, rounded half up to one decimal
    place, with a decimal comma."""
    # The shortest decimal representation of the float, so that 2.25 is
    # rounded as 2.25 and not as the binary value just below it.
    rounded = Decimal(str(seconds)).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)
    return f'[Pause {str(rounded).replace(".", ",")} s]'
