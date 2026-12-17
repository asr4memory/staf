"""Export for QualCoder, which links the transcript to the recording.

Each line holds one segment: the speaker in brackets, the start between hash
signs, and the text. QualCoder recognizes the first two by these delimiters.
"""

from staf.export.pauses import segment_texts, whole_seconds_marker
from staf.export.speakers import speaker_labels_by_id
from staf.export.timecode import hhmmssmmm
from staf.format.schema import Transcript

NO_SPEAKER = 'no speaker'
# Not [redacted]: QualCoder can take text in brackets for a speaker, also in
# the middle of a line.
REDACTION_MARKER = '(redacted)'
# QualCoder does not recognize a longer name as a speaker.
MAX_NAME_LENGTH = 63


def export_to_qualcoder(transcript: Transcript) -> bytes:
    """Text for QualCoder, to link the transcript to the recording.

    One line per segment, such as '[Alice] #00:00:04.200# Hello.', with its
    speaker, its start as HH:MM:SS.mmm and its text. Each pause is written into
    the text as <pN>, N being its length in whole seconds, rounded down.
    Redacted words are written as (redacted), because QualCoder can take text
    in brackets for a speaker.

    To code the speakers, select the identifier [Name] in QualCoder. Square
    brackets in a speaker name become parentheses, and a name is cut after 63
    characters, the most that QualCoder recognizes. A segment without a speaker
    is labelled [no speaker], because QualCoder would otherwise count it as the
    previous speaker's. If no segment has a speaker, the lines have no label.
    """
    speaker_labels = speaker_labels_by_id(transcript)
    texts = segment_texts(
        transcript,
        pause_marker=whole_seconds_marker,
        redaction_marker=REDACTION_MARKER,
    )
    has_speakers = any(segment.speakerId is not None for segment in transcript.segments)

    lines = []
    for segment, text in zip(transcript.segments, texts, strict=True):
        line = f'#{hhmmssmmm(segment.start)}# {text}\n'
        if has_speakers:
            name = (
                NO_SPEAKER
                if segment.speakerId is None
                # A name of spaces only would leave empty brackets.
                else _name(speaker_labels[segment.speakerId])
                or _name(segment.speakerId)
            )
            line = f'[{name}] {line}'
        lines.append(line)

    return ''.join(lines).encode('utf-8')


def _name(label: str) -> str:
    """The label as QualCoder recognizes it: on one line, without square
    brackets and not too long."""
    name = ' '.join(label.split()).replace('[', '(').replace(']', ')')
    return name[:MAX_NAME_LENGTH].rstrip()
