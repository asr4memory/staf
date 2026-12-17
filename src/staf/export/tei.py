"""Export as TEI XML, in two forms.

export_to_tei: one utterance per segment on a timeline, for digital editions
and text corpora. References are TEI pointers ('#t1').

export_to_iso_tei: word by word after ISO 24624 (TEI for transcriptions of
spoken language), for linguistic corpus tools such as EXMARaLDA, its
OrthoNormal and ZuMult. It follows the form of ISO 24624 that EXMARaLDA writes
and imports and Oral-History.Digital exports: references are bare ids ('t1'),
the ID/IDREF variant of the standard, because EXMARaLDA does not resolve
pointers; every block names a speaker, because EXMARaLDA drops a block without
one; the utterance, the contribution and every token of a block carry an id;
and the origin of the timeline is zero seconds since itself. The linked
entities are a taxonomy in the header and their mentions spans over the words.

In both, a redacted run is a gap with the reason Oral-History.Digital writes.
"""

import datetime
import re
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from dataclasses import dataclass, replace

from staf.export import view
from staf.export.speakers import speaker_labels_by_id
from staf.format.schema import Segment, Transcript

TEI_NAMESPACE = 'http://www.tei-c.org/ns/1.0'
XML_ID = '{http://www.w3.org/XML/1998/namespace}id'
XML_LANG = '{http://www.w3.org/XML/1998/namespace}lang'
# Punctuation at the end of a word, written as a separate pc token.
TRAILING_PUNCTUATION = re.compile(r'(.*?)([.,;:!?…]+)')
# The type prefix of a segment or word id, as from_whisper creates them.
ID_PREFIX = re.compile(r'^(seg|wrd)_')
# The person the ISO 24624 form names for a segment without a speaker.
NO_SPEAKER_ID = 'no-speaker'
NO_SPEAKER = '[no speaker]'
# The reason of a redacted run's gap, the one Oral-History.Digital writes for
# a passage that is not published.
REDACTION_REASON = 'not published'
# The type of the span group of the entity mentions, and the id of the
# taxonomy of the entities.
ENTITIES = 'entities'
# Stands for a gap while the text of an utterance is joined; XML text cannot
# contain it.
GAP = '\0'


def export_to_tei(
    transcript: Transcript,
    *,
    title: str,
    media_filename: str,
    media_type: str,
    duration: int,
    export_date: datetime.date,
    exported_by: str | None = None,
) -> bytes:
    """TEI XML with one utterance per segment on a timeline, and the title,
    the recording and the speakers in the header.

    media_filename and media_type (a MIME type) describe the recording; a type
    beginning with audio makes it audio, any other video. duration is its
    length in whole seconds, 0 for unknown. exported_by names the exporting
    application in the header sentence 'Exported from {exported_by} on
    {export_date}.'

    The text of an utterance is the segment's words joined, with a gap in
    place of each redacted run.
    """
    root, text = _document(
        transcript,
        title=title,
        media_filename=media_filename,
        media_type=media_type,
        duration=duration,
        export_date=export_date,
        exported_by=exported_by,
        entity_spans={},
        no_speaker=False,
    )
    utterances = _add_segment_body(text, transcript)
    return _serialized(root, mixed_content=utterances)


def export_to_iso_tei(
    transcript: Transcript,
    *,
    title: str,
    media_filename: str,
    media_type: str,
    duration: int,
    export_date: datetime.date,
    exported_by: str | None = None,
) -> bytes:
    """TEI XML word by word after ISO 24624, in the form EXMARaLDA imports.

    The arguments are those of export_to_tei. Each segment is an annotation
    block of word and punctuation tokens, each word on the timeline at its
    start, and a redacted run is a gap.

    The linked entities and their mentions are written as well. A mention is
    written when it is linked to an entity and none of its words is redacted,
    as in export_to_entities, and an entity when at least one of its mentions
    is written, so no name of a redacted passage is left in the file.
    """
    entity_spans = _entity_spans(transcript)
    root, text = _document(
        transcript,
        title=title,
        media_filename=media_filename,
        media_type=media_type,
        duration=duration,
        export_date=export_date,
        exported_by=exported_by,
        entity_spans=entity_spans,
        no_speaker=any(segment.speakerId is None for segment in transcript.segments),
    )
    _add_word_body(text, transcript, entity_spans)
    return _serialized(root)


def _document(
    transcript: Transcript,
    *,
    title: str,
    media_filename: str,
    media_type: str,
    duration: int,
    export_date: datetime.date,
    exported_by: str | None,
    entity_spans: dict[str, list['_EntitySpan']],
    no_speaker: bool,
) -> tuple[ET.Element, ET.Element]:
    """The root with the header, and the empty text element for the body.

    The entities of entity_spans are written in the header, and with
    no_speaker the person for segments without a speaker.
    """
    # The elements carry no namespace and the root declares it as the default.
    # ET.register_namespace is not used: its registry is process-wide, and
    # WeasyPrint registers its own namespace under the empty prefix.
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

    if entity_spans:
        _add_entities(header, transcript, entity_spans)

    profile_desc = ET.SubElement(header, 'profileDesc')
    if transcript.language is not None:
        ET.SubElement(
            ET.SubElement(profile_desc, 'langUsage'),
            'language',
            ident=transcript.language,
        )
    if transcript.speakers or no_speaker:
        _add_speakers(profile_desc, transcript, no_speaker=no_speaker)

    text = ET.SubElement(root, 'text')
    # Declared on the text as well, where ISO 24624 tools look for it.
    if transcript.language is not None:
        text.set(XML_LANG, transcript.language)
    return root, text


def _serialized(root: ET.Element, mixed_content: Sequence[ET.Element] = ()) -> bytes:
    """The indented document. The text of the elements of mixed_content is
    kept as it is, because the line breaks ET.indent puts between their
    children would be part of the text."""
    kept = [
        (element, element.text, [child.tail for child in element])
        for element in mixed_content
    ]
    ET.indent(root)
    for element, text, tails in kept:
        element.text = text
        for child, tail in zip(element, tails, strict=True):
            child.tail = tail
    return ET.tostring(root, encoding='utf-8', xml_declaration=True) + b'\n'


def _add_segment_body(text: ET.Element, transcript: Transcript) -> list[ET.Element]:
    """The timeline and one utterance per segment; returns the utterances."""
    body = ET.SubElement(text, 'body')
    times = {0.0}
    for segment in transcript.segments:
        times.add(segment.start)
        times.add(segment.end)
    point_ids = _add_timeline(body, times, iso=False)
    utterances = []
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
        _add_utterance_text(utterance, segment)
        utterances.append(utterance)
    return utterances


def _add_utterance_text(utterance: ET.Element, segment: Segment) -> None:
    """The segment's items joined with a single space, as segment_text joins
    them, with a gap in place of each redacted run."""
    texts = ' '.join(
        GAP if isinstance(item, view.Redaction) else item.text
        for item in view.items(segment)
    ).split(GAP)
    utterance.text = texts[0] or None
    for tail in texts[1:]:
        ET.SubElement(utterance, 'gap', reason=REDACTION_REASON).tail = tail or None


@dataclass(frozen=True)
class _Punctuation:
    text: str
    # The id of the word when the whole word is punctuation, else one derived
    # from the word it trails.
    id: str


@dataclass(frozen=True)
class _Pause:
    pause: view.Pause
    # Derived from what follows the pause, the segment or the word.
    id: str


@dataclass(frozen=True)
class _Block:
    id: str
    utterance_id: str
    segment: Segment
    # A pause between the previous segment and this one, written before the block.
    pause_before: _Pause | None
    tokens: list[view.Word | view.Redaction | _Punctuation | _Pause]


@dataclass(frozen=True)
class _EntitySpan:
    """A run of consecutive words of one written mention, within a segment."""

    first_word_id: str
    last_word_id: str
    entity_id: str
    type: str


def _add_word_body(
    text: ET.Element,
    transcript: Transcript,
    entity_spans: dict[str, list[_EntitySpan]],
) -> None:
    """The timeline, then one annotationBlock per segment, after ISO 24624.

    entity_spans holds the spans of the written mentions per segment id.
    """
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
        if block.pause_before is not None:
            times.add(block.pause_before.pause.start)
            times.add(block.pause_before.pause.end)
    point_ids = _add_timeline(text, times, iso=True)

    entity_names = {
        entity_id: entity.name for entity_id, entity in transcript.entities.items()
    }
    body = ET.SubElement(text, 'body')
    for block in blocks:
        if block.pause_before is not None:
            # Between the blocks a pause has its own place on the timeline, as
            # a block has.
            _add_pause(body, block.pause_before, point_ids)
        _add_annotation_block(
            body,
            block,
            point_ids,
            entity_spans.get(block.segment.id, []),
            entity_names,
        )


class _DerivedIds:
    """Ids for the elements that have none in staf, each made from the id of
    the segment or word it belongs to by replacing the type prefix: the block
    of seg_12 is ab_12."""

    def __init__(self, transcript: Transcript) -> None:
        self._taken = {segment.id for segment in transcript.segments} | {
            word.id for segment in transcript.segments for word in segment.words
        }

    def derive(self, prefix: str, staf_id: str) -> str:
        derived = f'{prefix}_{ID_PREFIX.sub("", staf_id)}'
        # seg_1 and wrd_1 differ in their type prefix only, so the second of
        # them keeps it.
        if derived in self._taken:
            derived = f'{prefix}_{staf_id}'
        self._taken.add(derived)
        return derived


def _blocks(transcript: Transcript) -> list[_Block]:
    """The tokens of each segment, from view.items_with_pauses. A pause within
    a segment is a token, a pause between segments precedes the block.

    Every token has an id, as the EXMARaLDA tools need: OrthoNormal writes a
    token without one with an empty id."""
    ids = _DerivedIds(transcript)
    blocks = []
    for segment, entries in zip(
        transcript.segments, view.items_with_pauses(transcript), strict=True
    ):
        pause_before = None
        tokens: list[view.Word | view.Redaction | _Punctuation | _Pause] = []
        for index, entry in enumerate(entries):
            if isinstance(entry, view.Pause):
                # A pause is always followed by an item of its segment.
                following = entries[index + 1]
                if tokens:
                    following_id = (
                        following.id
                        if isinstance(following, view.Word)
                        else following.first_word_id
                    )
                    tokens.append(_Pause(entry, ids.derive('pau', following_id)))
                else:
                    pause_before = _Pause(entry, ids.derive('pau', segment.id))
            elif isinstance(entry, view.Word):
                tokens.extend(_word_tokens(entry, ids))
            else:
                tokens.append(entry)
        blocks.append(
            _Block(
                ids.derive('ab', segment.id),
                ids.derive('utt', segment.id),
                segment,
                pause_before,
                tokens,
            )
        )

    return blocks


def _word_tokens(word: view.Word, ids: _DerivedIds) -> list[view.Word | _Punctuation]:
    """The word and its trailing punctuation as separate tokens, the word
    without the punctuation. A word of punctuation only is one punctuation
    token with the word's id, so every word id is in the file."""
    match = TRAILING_PUNCTUATION.fullmatch(word.text)
    if match is None:
        return [word]
    if not match.group(1):
        return [_Punctuation(match.group(2), word.id)]
    return [
        replace(word, text=match.group(1)),
        _Punctuation(match.group(2), ids.derive('pc', word.id)),
    ]


def _entity_spans(transcript: Transcript) -> dict[str, list[_EntitySpan]]:
    """The spans of the written mentions, per segment id, in word order.

    A mention is written when it is linked to an entity and none of its words
    is redacted. Each run of consecutive words of one mention is one span.
    """
    redacted = {
        word.mentionId
        for segment in transcript.segments
        for word in segment.words
        if word.mentionId is not None and word.redactionId is not None
    }
    written = {
        mention_id: mention
        for mention_id, mention in transcript.mentions.items()
        if mention.entityId is not None and mention_id not in redacted
    }

    spans = {}
    for segment in transcript.segments:
        runs: list[list[str]] = []
        previous_mention_id = None
        for word in segment.words:
            if word.mentionId in written:
                if word.mentionId == previous_mention_id:
                    runs[-1][1] = word.id
                else:
                    runs.append([word.id, word.id, word.mentionId])
            previous_mention_id = word.mentionId
        if runs:
            spans[segment.id] = [
                _EntitySpan(
                    first_word_id,
                    last_word_id,
                    written[mention_id].entityId,
                    written[mention_id].type,
                )
                for first_word_id, last_word_id, mention_id in runs
            ]

    return spans


def _add_entities(
    header: ET.Element,
    transcript: Transcript,
    entity_spans: dict[str, list[_EntitySpan]],
) -> None:
    """The entities of the written mentions, in stored order, as a taxonomy:
    the place where Oral-History.Digital writes the entries its spans refer to.
    A taxonomy rather than a list of persons, because EXMARaLDA takes every
    person in the file for a speaker."""
    entity_ids = {span.entity_id for spans in entity_spans.values() for span in spans}
    taxonomy = ET.SubElement(
        ET.SubElement(ET.SubElement(header, 'encodingDesc'), 'classDecl'),
        'taxonomy',
    )
    taxonomy.set(XML_ID, ENTITIES)
    for entity_id, entity in transcript.entities.items():
        if entity_id not in entity_ids:
            continue
        category = ET.SubElement(taxonomy, 'category')
        category.set(XML_ID, entity_id)
        description = ET.SubElement(category, 'catDesc')
        ET.SubElement(description, 'gloss').text = entity.name
        if entity.wikidataId is not None:
            ET.SubElement(description, 'idno', type='Wikidata').text = entity.wikidataId


def _add_annotation_block(
    body: ET.Element,
    block: _Block,
    point_ids: dict[float, str],
    entity_spans: list[_EntitySpan],
    entity_names: dict[str, str],
) -> None:
    segment = block.segment
    start_id = point_ids[segment.start]
    end_id = point_ids[segment.end]
    annotation_block = ET.SubElement(
        body, 'annotationBlock', start=start_id, end=end_id
    )
    annotation_block.set(XML_ID, block.id)
    annotation_block.set(
        'who', NO_SPEAKER_ID if segment.speakerId is None else segment.speakerId
    )

    utterance = ET.SubElement(annotation_block, 'u')
    utterance.set(XML_ID, block.utterance_id)
    seg = ET.SubElement(utterance, 'seg', type='contribution')
    # The staf id is kept, so a TEI file can be traced back to the transcript.
    seg.set(XML_ID, segment.id)
    ET.SubElement(seg, 'anchor', synch=start_id)
    for token in block.tokens:
        if isinstance(token, view.Word):
            _add_word(seg, token.id, token.text, point_ids[token.start])
        elif isinstance(token, view.Redaction):
            # A redacted run is one gap, with the id of the first word of the run.
            gap = ET.SubElement(
                seg, 'gap', reason=REDACTION_REASON, synch=point_ids[token.start]
            )
            gap.set(XML_ID, token.first_word_id)
        elif isinstance(token, _Punctuation):
            punctuation = ET.SubElement(seg, 'pc')
            punctuation.set(XML_ID, token.id)
            punctuation.text = token.text
        else:
            _add_pause(seg, token)
    ET.SubElement(seg, 'anchor', synch=end_id)

    if entity_spans:
        span_group = ET.SubElement(annotation_block, 'spanGrp', type=ENTITIES)
        for entity_span in entity_spans:
            span = ET.SubElement(
                span_group,
                'span',
                {
                    'from': entity_span.first_word_id,
                    'to': entity_span.last_word_id,
                    'type': entity_span.type,
                    'corresp': entity_span.entity_id,
                },
            )
            span.text = entity_names[entity_span.entity_id]


def _add_word(seg: ET.Element, word_id: str, text: str, point_id: str) -> None:
    element = ET.SubElement(seg, 'w', synch=point_id)
    element.set(XML_ID, word_id)
    element.text = text


def _add_pause(
    parent: ET.Element,
    token: _Pause,
    point_ids: dict[float, str] | None = None,
) -> None:
    """A pause with its id and duration; with point_ids, also with its start
    and end."""
    pause = token.pause
    element = ET.SubElement(parent, 'pause', dur=f'PT{_seconds(pause.duration)}S')
    element.set(XML_ID, token.id)
    if point_ids is not None:
        element.set('start', point_ids[pause.start])
        element.set('end', point_ids[pause.end])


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


def _add_speakers(
    profile_desc: ET.Element, transcript: Transcript, *, no_speaker: bool
) -> None:
    """One person per speaker, and with no_speaker one for the segments
    without a speaker. n holds the label, the abbreviation EXMARaLDA shows."""
    speaker_labels = speaker_labels_by_id(transcript)
    persons = [
        (speaker.id, speaker_labels[speaker.id]) for speaker in transcript.speakers
    ]
    if no_speaker:
        persons.append((NO_SPEAKER_ID, NO_SPEAKER))
    list_person = ET.SubElement(ET.SubElement(profile_desc, 'particDesc'), 'listPerson')
    for person_id, label in persons:
        person = ET.SubElement(list_person, 'person')
        person.set(XML_ID, person_id)
        person.set('n', label)
        ET.SubElement(person, 'persName').text = label


def _add_timeline(
    parent: ET.Element, times: set[float], *, iso: bool
) -> dict[float, str]:
    """Write one point per distinct time; map each time to its id.

    The origin t0 is at zero seconds, so times must contain 0.0. In the ISO
    24624 form, references are bare ids and the origin is, as EXMARaLDA writes
    it, zero seconds since itself: the EXMARaLDA tools take only a point with
    an interval for a time. Otherwise references are TEI pointers and the
    origin has its absolute time.
    """
    origin = 't0' if iso else '#t0'
    timeline = ET.SubElement(parent, 'timeline', unit='s', origin=origin)
    point_ids = {}
    for index, time in enumerate(sorted(times)):
        point_id = f't{index}'
        point_ids[time] = point_id
        if index == 0 and iso:
            when = ET.SubElement(timeline, 'when', interval='0', since=origin)
        elif index == 0:
            when = ET.SubElement(timeline, 'when', absolute='00:00:00')
        else:
            when = ET.SubElement(
                timeline, 'when', interval=_seconds(time), since=origin
            )
        when.set(XML_ID, point_id)

    return point_ids


def _seconds(time: float) -> str:
    """Seconds with at most three decimal places and no trailing zeros."""
    return f'{time:.3f}'.rstrip('0').rstrip('.')
