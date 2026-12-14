"""Export as TEI XML, in one of two layouts.

segments: one utterance per segment on a timeline, for digital editions and
text corpora. words: word by word after ISO 24624 (TEI for transcriptions of
spoken language), for linguistic corpus tools.
"""

import datetime
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, replace
from typing import Literal

from staf.export import view
from staf.export.speakers import speaker_labels_by_id
from staf.export.words import REDACTION_MARKER, segment_text
from staf.format.schema import Segment, Transcript

TEI_NAMESPACE = 'http://www.tei-c.org/ns/1.0'
XML_ID = '{http://www.w3.org/XML/1998/namespace}id'
XML_LANG = '{http://www.w3.org/XML/1998/namespace}lang'
# Punctuation at the end of a word, written as a separate pc token.
TRAILING_PUNCTUATION = re.compile(r'(.*?)([.,;:!?…]+)')


def export_to_tei(
    transcript: Transcript,
    *,
    title: str,
    media_filename: str,
    media_type: str,
    duration: int,
    export_date: datetime.date,
    layout: Literal['segments', 'words'],
    exported_by: str | None = None,
) -> bytes:
    """TEI XML, with the title, the recording and the speakers in the header.

    media_filename and media_type (a MIME type) describe the recording; a type
    beginning with audio makes it audio, any other video. duration is its
    length in whole seconds, 0 for unknown. exported_by names the exporting
    application in the header sentence 'Exported from {exported_by} on
    {export_date}.'

    layout is segments for one utterance per segment on a timeline, or words
    for word by word after ISO 24624. Any other layout raises ValueError.
    """
    # The elements carry no namespace and the root declares it as the default.
    # ET.register_namespace is not used: its registry is process-wide, and
    # WeasyPrint registers its own namespace under the empty prefix.
    if layout not in ('segments', 'words'):
        raise ValueError(f'unknown layout: {layout!r}')

    root = ET.Element('TEI', xmlns=TEI_NAMESPACE)
    if transcript.language is not None:
        root.set(XML_LANG, transcript.language)

    header = ET.SubElement(root, 'teiHeader')
    file_desc = ET.SubElement(header, 'fileDesc')
    ET.SubElement(ET.SubElement(file_desc, 'titleStmt'), 'title').text = title
    source = f' from {exported_by}' if exported_by else ''
    ET.SubElement(
        ET.SubElement(file_desc, 'publicationStmt'), 'p'
    ).text = f'Exported{source} on {export_date.isoformat()}.'
    _add_recording(
        ET.SubElement(file_desc, 'sourceDesc'), media_filename, media_type, duration
    )

    profile_desc = ET.SubElement(header, 'profileDesc')
    if transcript.language is not None:
        ET.SubElement(
            ET.SubElement(profile_desc, 'langUsage'),
            'language',
            ident=transcript.language,
        )
    if transcript.speakers:
        _add_speakers(profile_desc, transcript)

    text = ET.SubElement(root, 'text')
    if layout == 'words':
        _add_word_body(text, transcript)
    else:
        _add_segment_body(text, transcript)

    ET.indent(root)
    return ET.tostring(root, encoding='utf-8', xml_declaration=True) + b'\n'


def _add_segment_body(text: ET.Element, transcript: Transcript) -> None:
    body = ET.SubElement(text, 'body')
    times = {0.0}
    for segment in transcript.segments:
        times.add(segment.start)
        times.add(segment.end)
    point_ids = _add_timeline(body, times)
    for segment in transcript.segments:
        utterance = ET.SubElement(
            body,
            'u',
            start=f'#{point_ids[segment.start]}',
            end=f'#{point_ids[segment.end]}',
        )
        # The staf id is kept, so a TEI file can be traced back to the transcript.
        utterance.set(XML_ID, segment.id)
        if segment.speakerId is not None:
            utterance.set('who', f'#{segment.speakerId}')
        utterance.text = segment_text(segment)


@dataclass(frozen=True)
class _Punctuation:
    text: str


@dataclass(frozen=True)
class _Block:
    segment: Segment
    # A pause between the previous segment and this one, written before the block.
    pause_before: view.Pause | None
    tokens: list[view.Word | view.Redaction | _Punctuation | view.Pause]


def _add_word_body(text: ET.Element, transcript: Transcript) -> None:
    """The timeline, then one annotationBlock per segment, after ISO 24624."""
    blocks = _blocks(transcript)

    times = {0.0}
    for block in blocks:
        times.add(block.segment.start)
        times.add(block.segment.end)
        times.update(
            token.start
            for token in block.tokens
            if isinstance(token, view.Word | view.Redaction)
        )
    point_ids = _add_timeline(text, times)

    body = ET.SubElement(text, 'body')
    for block in blocks:
        if block.pause_before is not None:
            _add_pause(body, block.pause_before)
        _add_annotation_block(body, block, point_ids)


def _blocks(transcript: Transcript) -> list[_Block]:
    """The tokens of each segment, from view.items_with_pauses. A pause within
    a segment is a token, a pause between segments precedes the block."""
    blocks = []
    for segment, entries in zip(
        transcript.segments, view.items_with_pauses(transcript), strict=True
    ):
        pause_before = None
        tokens: list[view.Word | view.Redaction | _Punctuation | view.Pause] = []
        for entry in entries:
            if isinstance(entry, view.Pause):
                if tokens:
                    tokens.append(entry)
                else:
                    pause_before = entry
            elif isinstance(entry, view.Word):
                tokens.extend(_word_tokens(entry))
            else:
                tokens.append(entry)
        blocks.append(_Block(segment, pause_before, tokens))

    return blocks


def _word_tokens(word: view.Word) -> list[view.Word | _Punctuation]:
    """The word and its trailing punctuation as separate tokens, the word
    without the punctuation."""
    match = TRAILING_PUNCTUATION.fullmatch(word.text)
    if match is None:
        return [word]
    if not match.group(1):
        return [_Punctuation(match.group(2))]
    return [replace(word, text=match.group(1)), _Punctuation(match.group(2))]


def _add_annotation_block(
    body: ET.Element, block: _Block, point_ids: dict[float, str]
) -> None:
    segment = block.segment
    annotation_block = ET.SubElement(
        body,
        'annotationBlock',
        start=f'#{point_ids[segment.start]}',
        end=f'#{point_ids[segment.end]}',
    )
    # The staf id is kept, so a TEI file can be traced back to the transcript.
    annotation_block.set(XML_ID, segment.id)
    if segment.speakerId is not None:
        annotation_block.set('who', f'#{segment.speakerId}')

    seg = ET.SubElement(
        ET.SubElement(annotation_block, 'u'), 'seg', type='contribution'
    )
    ET.SubElement(seg, 'anchor', synch=f'#{point_ids[segment.start]}')
    for token in block.tokens:
        if isinstance(token, view.Word):
            _add_word(seg, token.id, token.text, point_ids[token.start])
        elif isinstance(token, view.Redaction):
            # A redaction is one word, with the id of the first word of its run.
            _add_word(
                seg, token.first_word_id, REDACTION_MARKER, point_ids[token.start]
            )
        elif isinstance(token, _Punctuation):
            ET.SubElement(seg, 'pc').text = token.text
        else:
            _add_pause(seg, token)
    ET.SubElement(seg, 'anchor', synch=f'#{point_ids[segment.end]}')


def _add_word(seg: ET.Element, word_id: str, text: str, point_id: str) -> None:
    element = ET.SubElement(seg, 'w', synch=f'#{point_id}')
    element.set(XML_ID, word_id)
    element.text = text


def _add_pause(parent: ET.Element, pause: view.Pause) -> None:
    ET.SubElement(parent, 'pause', dur=f'PT{_seconds(pause.duration)}S')


def _add_recording(
    source_desc: ET.Element, media_filename: str, media_type: str, duration: int
) -> None:
    kind = 'audio' if media_type.startswith('audio') else 'video'
    # Always written, because TEI requires sourceDesc to have content.
    recording = ET.SubElement(
        ET.SubElement(source_desc, 'recordingStmt'), 'recording', type=kind
    )
    # dur="PT0S" would state that the recording has no length.
    if duration > 0:
        recording.set('dur', f'PT{duration}S')
    ET.SubElement(recording, 'media', url=media_filename, mimeType=media_type)


def _add_speakers(profile_desc: ET.Element, transcript: Transcript) -> None:
    speaker_labels = speaker_labels_by_id(transcript)
    list_person = ET.SubElement(ET.SubElement(profile_desc, 'particDesc'), 'listPerson')
    for speaker in transcript.speakers:
        person = ET.SubElement(list_person, 'person')
        person.set(XML_ID, speaker.id)
        ET.SubElement(person, 'persName').text = speaker_labels[speaker.id]


def _add_timeline(parent: ET.Element, times: set[float]) -> dict[float, str]:
    """Write one point per distinct time; map each time to its id.

    The origin t0 is at zero seconds, so times must contain 0.0.
    """
    timeline = ET.SubElement(parent, 'timeline', unit='s', origin='#t0')
    point_ids = {}
    for index, time in enumerate(sorted(times)):
        point_id = f't{index}'
        point_ids[time] = point_id
        if index == 0:
            when = ET.SubElement(timeline, 'when', absolute='00:00:00')
        else:
            when = ET.SubElement(timeline, 'when', interval=_seconds(time), since='#t0')
        when.set(XML_ID, point_id)

    return point_ids


def _seconds(time: float) -> str:
    """Seconds with at most three decimal places and no trailing zeros."""
    return f'{time:.3f}'.rstrip('0').rstrip('.')
