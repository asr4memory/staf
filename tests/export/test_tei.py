import datetime
import xml.etree.ElementTree as ET

import pytest

from staf.export import export_to_iso_tei, export_to_tei
from staf.format.schema import parse_staf_content

TEI = '{http://www.tei-c.org/ns/1.0}'
XML_ID = '{http://www.w3.org/XML/1998/namespace}id'
XML_LANG = '{http://www.w3.org/XML/1998/namespace}lang'


def exported(transcript, export=export_to_tei, **overrides):
    arguments = {
        'title': 'Interview mit Alice',
        'media_filename': 'interview.wav',
        'media_type': 'audio/wav',
        'duration': 3600,
        'export_date': datetime.date(2026, 10, 18),
    } | overrides
    return export(transcript, **arguments)


def parsed(transcript, **overrides):
    return ET.fromstring(exported(transcript, **overrides))


def content(element):
    """The text of an element, with each child as its tag in brackets."""
    parts = [element.text or '']
    for child in element:
        parts += [f'[{child.tag.removeprefix(TEI)}]', child.tail or '']
    return ''.join(parts)


def test_the_document_starts_with_an_xml_declaration(export_transcript):
    assert exported(export_transcript).startswith(
        b"<?xml version='1.0' encoding='utf-8'?>\n<TEI "
    )


def test_the_header_names_the_transcript_and_the_export_date(export_transcript):
    root = parsed(export_transcript)

    assert root.find(f'.//{TEI}titleStmt/{TEI}title').text == 'Interview mit Alice'
    assert (
        root.find(f'.//{TEI}publicationStmt/{TEI}p').text == 'Exported on 2026-10-18.'
    )


def test_the_header_names_the_exporting_application(export_transcript):
    root = parsed(export_transcript, exported_by='the Media Management Tool')

    assert root.find(f'.//{TEI}publicationStmt/{TEI}p').text == (
        'Exported from the Media Management Tool on 2026-10-18.'
    )


def test_the_header_describes_the_recording(export_transcript):
    recording = parsed(export_transcript).find(f'.//{TEI}recording')

    assert recording.get('type') == 'audio'
    assert recording.get('dur') == 'PT3600S'
    media = recording.find(f'{TEI}media')
    assert media.get('url') == 'interview.wav'
    assert media.get('mimeType') == 'audio/wav'


def test_a_file_that_is_not_audio_is_a_video_recording(export_transcript):
    root = parsed(export_transcript, media_type='video/mp4')

    assert root.find(f'.//{TEI}recording').get('type') == 'video'


def test_a_zero_duration_omits_only_the_duration(export_transcript):
    recording = parsed(export_transcript, duration=0).find(
        f'.//{TEI}sourceDesc/{TEI}recordingStmt/{TEI}recording'
    )

    assert recording.get('dur') is None
    assert recording.find(f'{TEI}media').get('url') == 'interview.wav'


def test_the_language_is_declared(export_transcript):
    root = parsed(export_transcript)

    assert root.get(XML_LANG) == 'de'
    assert root.find(f'{TEI}text').get(XML_LANG) == 'de'
    assert root.find(f'.//{TEI}langUsage/{TEI}language').get('ident') == 'de'


def test_a_null_language_omits_the_language_declarations(export_content):
    export_content['language'] = None
    root = parsed(parse_staf_content(export_content))

    assert root.get(XML_LANG) is None
    assert root.find(f'{TEI}text').get(XML_LANG) is None
    assert root.find(f'.//{TEI}langUsage') is None


def test_every_speaker_is_a_person_labelled_in_n(export_transcript):
    persons = parsed(export_transcript).findall(f'.//{TEI}listPerson/{TEI}person')

    assert [
        (p.get(XML_ID), p.get('n'), p.find(f'{TEI}persName').text) for p in persons
    ] == [
        ('s1', 'Alice', 'Alice'),
        ('s2', 's2', 's2'),
    ]


def test_no_speakers_omits_the_participant_list(export_content):
    export_content['speakers'] = []
    for segment in export_content['segments']:
        segment['speakerId'] = None
        for word in segment['words']:
            word['speakerId'] = None
    root = parsed(parse_staf_content(export_content))

    assert root.find(f'.//{TEI}particDesc') is None


def test_the_timeline_has_one_point_per_distinct_timestamp(export_transcript):
    timeline = parsed(export_transcript).find(f'.//{TEI}timeline')

    assert timeline.get('unit') == 's'
    assert timeline.get('origin') == '#t0'
    points = [
        (when.get(XML_ID), when.get('absolute'), when.get('interval'))
        for when in timeline.findall(f'{TEI}when')
    ]
    # sg1 ends where sg2 starts, so 4.2 is one point.
    assert points == [
        ('t0', '00:00:00', None),
        ('t1', None, '4.2'),
        ('t2', None, '7.9'),
        ('t3', None, '8.5'),
        ('t4', None, '10'),
    ]
    for when in timeline.findall(f'{TEI}when')[1:]:
        assert when.get('since') == '#t0'


def test_a_segment_not_starting_at_zero_still_has_the_origin(export_content):
    # Only sg3 is kept, so the maps its words do not reference are emptied.
    export_content['segments'] = export_content['segments'][2:]
    export_content['mentions'] = {}
    export_content['entities'] = {}
    export_content['redactions'] = {}
    timeline = parsed(parse_staf_content(export_content)).find(f'.//{TEI}timeline')

    whens = timeline.findall(f'{TEI}when')
    assert [when.get(XML_ID) for when in whens] == ['t0', 't1', 't2']
    assert whens[1].get('interval') == '8.5'


def test_every_segment_is_an_utterance(export_transcript):
    utterances = parsed(export_transcript).findall(f'.//{TEI}body/{TEI}u')

    assert [
        (u.get(XML_ID), u.get('who'), u.get('start'), u.get('end'), content(u))
        for u in utterances
    ] == [
        ('sg1', '#s1', '#t0', '#t1', 'Hi, wie geht es dir?'),
        ('sg2', '#s2', '#t1', '#t2', 'Ich wohne [gap]'),
        ('sg3', None, '#t3', '#t4', 'Aha, schön.'),
    ]


def test_a_redacted_run_is_a_gap_in_the_text_of_its_utterance(export_transcript):
    result = exported(export_transcript)

    assert b'>Ich wohne <gap reason="not published" /></u>' in result
    assert b'Berlin' not in result
    assert b'[redacted]' not in result


def test_the_text_around_gaps_is_joined_with_single_spaces(export_content):
    # r2 at the start of sg1, r3 right after it.
    export_content['redactions'] |= {'r2': {}, 'r3': {}}
    words = export_content['segments'][0]['words']
    words[0]['redactionId'] = 'r2'
    words[1]['redactionId'] = 'r3'
    utterance = parsed(parse_staf_content(export_content)).find(f'.//{TEI}u')

    assert utterance.text is None
    assert [gap.tail for gap in utterance] == [' ', ' geht es dir?']


def test_markup_characters_are_escaped_by_the_serialiser(export_content):
    export_content['speakers'][0]['name'] = 'A & <B>'
    export_content['segments'][0]['words'][0]['word'] = '<Hi>'
    result = exported(parse_staf_content(export_content))

    assert b'A &amp; &lt;B&gt;' in result
    root = ET.fromstring(result)
    assert root.find(f'.//{TEI}persName').text == 'A & <B>'
    assert root.find(f'.//{TEI}u').text.startswith('<Hi>')


def test_the_tei_namespace_is_the_default_after_another_is_registered(
    export_transcript, monkeypatch
):
    # WeasyPrint registers its own namespace under the empty prefix in the
    # process-wide registry of ElementTree.
    monkeypatch.setattr(ET, '_namespace_map', dict(ET._namespace_map))
    ET.register_namespace('', 'http://www.w3.org/2000/svg')

    assert b'\n<TEI xmlns="http://www.tei-c.org/ns/1.0"' in exported(export_transcript)


# export_to_iso_tei, word by word after ISO 24624.


def words_root(transcript):
    return parsed(transcript, export=export_to_iso_tei)


def times(root):
    """Each timeline point's id mapped to its time in seconds."""
    return {
        when.get(XML_ID): float(when.get('interval') or 0)
        for when in root.iter(f'{TEI}when')
    }


def tokens(block):
    """The tokens of a block's contribution as (tag, text) pairs."""
    seg = block.find(f'{TEI}u/{TEI}seg')
    return [
        (element.tag.removeprefix(TEI), element.text)
        for element in seg
        if element.tag != f'{TEI}anchor'
    ]


def test_the_timeline_precedes_the_body_in_the_text(export_transcript):
    text = words_root(export_transcript).find(f'{TEI}text')

    assert [child.tag for child in text] == [f'{TEI}timeline', f'{TEI}body']


def test_every_segment_is_an_annotation_block_from_its_start_to_its_end(
    export_transcript,
):
    root = words_root(export_transcript)
    points = times(root)
    blocks = root.findall(f'.//{TEI}body/{TEI}annotationBlock')

    assert [
        (
            block.get(XML_ID),
            block.get('who'),
            points[block.get('start').removeprefix('#')],
            points[block.get('end').removeprefix('#')],
        )
        for block in blocks
    ] == [
        ('ab_sg1', 's1', 0.0, 4.2),
        ('ab_sg2', 's2', 4.2, 7.9),
        ('ab_sg3', 'no-speaker', 8.5, 10.0),
    ]
    utterance = blocks[0].find(f'{TEI}u')
    assert utterance.get(XML_ID) == 'utt_sg1'
    seg = utterance.find(f'{TEI}seg')
    # The staf id of the segment.
    assert seg.get(XML_ID) == 'sg1'
    assert seg.get('type') == 'contribution'
    anchors = seg.findall(f'{TEI}anchor')
    assert [anchors[0], anchors[-1]] == [seg[0], seg[-1]]
    assert anchors[0].get('synch') == blocks[0].get('start')
    assert anchors[-1].get('synch') == blocks[0].get('end')


def test_words_and_trailing_punctuation_are_separate_tokens(export_transcript):
    blocks = words_root(export_transcript).findall(f'.//{TEI}annotationBlock')

    assert tokens(blocks[0]) == [
        ('w', 'Hi'),
        ('pc', ','),
        ('w', 'wie'),
        ('w', 'geht'),
        ('w', 'es'),
        ('w', 'dir'),
        ('pc', '?'),
    ]


def test_every_word_is_synchronised_to_its_start(export_transcript):
    root = words_root(export_transcript)
    points = times(root)
    words = root.find(f'.//{TEI}annotationBlock').findall(f'.//{TEI}w')

    assert [
        (w.get(XML_ID), points[w.get('synch').removeprefix('#')]) for w in words
    ] == [('w1', 0.0), ('w2', 0.4), ('w3', 1.1), ('w4', 1.7), ('w5', 2.1)]


def test_a_redacted_run_is_one_gap_at_the_start_of_the_run(export_transcript):
    root = words_root(export_transcript)
    points = times(root)
    block = root.findall(f'.//{TEI}annotationBlock')[1]

    assert tokens(block) == [('w', 'Ich'), ('w', 'wohne'), ('gap', None)]
    gap = block.find(f'.//{TEI}gap')
    assert gap.get('reason') == 'not published'
    assert gap.get(XML_ID) == 'w8'
    assert points[gap.get('synch')] == 5.5
    assert b'Berlin' not in exported(export_transcript, export=export_to_iso_tei)


def test_a_word_of_punctuation_only_is_a_punctuation_token(export_content):
    export_content['segments'][2]['words'][1]['word'] = '…'
    root = words_root(parse_staf_content(export_content))

    block = root.findall(f'.//{TEI}annotationBlock')[2]
    assert tokens(block) == [
        ('w', 'Aha'),
        ('pc', ','),
        ('pc', '…'),
    ]
    # The trailing comma of w10 is no word of its own; the word '…' is.
    assert [pc.get(XML_ID) for pc in block.iter(f'{TEI}pc')] == ['pc_w10', 'w11']


def test_a_pause_within_a_segment_is_between_its_words(export_content):
    words = export_content['segments'][0]['words']
    # w2 ends at 1.0; the words after it start 2.5 s later.
    words[2].update(start=3.5, end=3.7)
    words[3].update(start=3.8, end=3.9)
    words[4].update(start=4.0, end=4.2)
    block = words_root(parse_staf_content(export_content)).find(
        f'.//{TEI}annotationBlock'
    )

    seg = block.find(f'{TEI}u/{TEI}seg')
    pause = seg.find(f'{TEI}pause')
    assert pause.get('dur') == 'PT2.5S'
    # Named after the word that follows it.
    assert pause.get(XML_ID) == 'pau_w3'
    assert [child.tag.removeprefix(TEI) for child in seg][3:6] == ['w', 'pause', 'w']


@pytest.mark.parametrize(('gap', 'expected'), [(1.9, None), (2.6, 'PT2.6S')])
def test_a_pause_between_segments_is_in_the_body_between_the_blocks(
    export_content, gap, expected
):
    # sg2 ends at 7.9; sg3 is moved so that it starts gap seconds later.
    start = 7.9 + gap
    export_content['segments'][2].update(start=start, end=start + 1.5)
    export_content['segments'][2]['words'][0].update(start=start, end=start + 0.7)
    export_content['segments'][2]['words'][1].update(start=start + 0.8, end=start + 1.5)
    root = words_root(parse_staf_content(export_content))
    body = root.find(f'.//{TEI}body')

    children = [child.tag.removeprefix(TEI) for child in body]
    if expected is None:
        assert 'pause' not in children
    else:
        assert children == [
            'annotationBlock',
            'annotationBlock',
            'pause',
            'annotationBlock',
        ]
        pause = body.find(f'{TEI}pause')
        assert pause.get('dur') == expected
        assert pause.get(XML_ID) == 'pau_sg3'
        # From the end of w9, the last word of sg2, to the start of w10.
        points = times(root)
        assert (points[pause.get('start')], points[pause.get('end')]) == (7.9, start)


def test_every_token_has_an_id_of_its_own(export_content):
    # A pause within sg1, a pause between sg2 and sg3, and a redacted run.
    words = export_content['segments'][0]['words']
    words[2].update(start=3.5, end=3.7)
    words[3].update(start=3.8, end=3.9)
    words[4].update(start=4.0, end=4.2)
    export_content['segments'][2].update(start=10.5, end=12.0)
    export_content['segments'][2]['words'][0].update(start=10.5, end=11.2)
    export_content['segments'][2]['words'][1].update(start=11.3, end=12.0)
    root = words_root(parse_staf_content(export_content))

    tokens = [
        element
        for element in root.find(f'.//{TEI}body').iter()
        if element.tag.removeprefix(TEI) in ('w', 'pc', 'pause', 'gap')
    ]
    ids = [token.get(XML_ID) for token in tokens]
    assert {token.tag.removeprefix(TEI) for token in tokens} == {
        'w',
        'pc',
        'pause',
        'gap',
    }
    assert None not in ids
    assert len(set(ids)) == len(ids)


def test_a_derived_id_has_a_type_prefix_in_place_of_that_of_the_staf_id(
    export_content,
):
    # sg3 starts 2.6 s after sg2, with a pause of 2.2 s between its words.
    segment = export_content['segments'][2]
    segment.update(id='seg_1', start=10.5, end=14.0)
    segment['words'][0].update(id='wrd_1', start=10.5, end=10.8)
    segment['words'][1].update(id='wrd_2', start=13.0, end=14.0)
    root = words_root(parse_staf_content(export_content))

    block = root.findall(f'.//{TEI}annotationBlock')[2]
    assert block.get(XML_ID) == 'ab_1'
    assert root.find(f'.//{TEI}body/{TEI}pause').get(XML_ID) == 'pau_1'
    assert [element.get(XML_ID) for element in block.iter() if element.get(XML_ID)] == [
        *('ab_1', 'utt_1', 'seg_1'),
        *('wrd_1', 'pc_1', 'pau_2', 'wrd_2', 'pc_2'),
    ]


def test_a_derived_id_that_is_taken_keeps_the_whole_staf_id(export_content):
    # The pauses before seg_1 and before wrd_1 would both be pau_1.
    segment = export_content['segments'][2]
    segment.update(id='seg_1', start=10.5, end=14.0)
    segment['words'][0].update(id='wrd_2', start=10.5, end=10.8)
    segment['words'][1].update(id='wrd_1', start=13.0, end=14.0)
    root = words_root(parse_staf_content(export_content))

    pauses = [pause.get(XML_ID) for pause in root.iter(f'{TEI}pause')]
    assert pauses == ['pau_1', 'pau_wrd_1']


def test_the_origin_of_the_iso_timeline_is_zero_since_itself(export_transcript):
    # As EXMARaLDA writes it; its tools take only a point with an interval.
    timeline = words_root(export_transcript).find(f'.//{TEI}timeline')

    origin = timeline.find(f'{TEI}when')
    assert timeline.get('origin') == 't0'
    assert (origin.get(XML_ID), origin.get('interval'), origin.get('since')) == (
        't0',
        '0',
        't0',
    )
    assert origin.get('absolute') is None


def test_the_iso_form_refers_by_bare_ids(export_transcript):
    # EXMARaLDA resolves only bare ids, not TEI pointers.
    root = words_root(export_transcript)
    references = [
        element.get(attribute)
        for element in root.iter()
        for attribute in ('who', 'start', 'end', 'synch', 'since', 'origin')
        if element.get(attribute) is not None
    ]

    assert references
    assert not [reference for reference in references if reference.startswith('#')]
    ids = {element.get(XML_ID) for element in root.iter()}
    assert set(references) <= ids


def test_a_segment_without_speaker_is_the_no_speaker_persons(export_transcript):
    root = words_root(export_transcript)
    persons = root.findall(f'.//{TEI}listPerson/{TEI}person')

    assert [(p.get(XML_ID), p.get('n')) for p in persons] == [
        ('s1', 'Alice'),
        ('s2', 's2'),
        ('no-speaker', '[no speaker]'),
    ]


def test_every_segment_with_a_speaker_omits_the_no_speaker_person(export_content):
    export_content['segments'][2]['speakerId'] = 's1'
    root = words_root(parse_staf_content(export_content))

    persons = root.findall(f'.//{TEI}listPerson/{TEI}person')
    assert [p.get(XML_ID) for p in persons] == ['s1', 's2']


def test_no_written_mention_writes_no_entities(export_transcript):
    # m1 is redacted and m2 is not linked, so neither is written.
    root = words_root(export_transcript)

    assert root.find(f'.//{TEI}encodingDesc') is None
    assert root.find(f'.//{TEI}spanGrp') is None


@pytest.fixture
def linked_content(export_content):
    """export_content with the linked mention m3 over 'Ich wohne' in sg2."""
    export_content['entities']['e2'] = {
        'name': 'Alice Muster',
        'type': 'PER',
        'wikidataId': None,
    }
    export_content['mentions']['m3'] = {'type': 'PER', 'score': 0.7, 'entityId': 'e2'}
    for word in export_content['segments'][1]['words'][:2]:
        word['mentionId'] = 'm3'
    return export_content


def test_a_written_mention_is_a_span_over_its_words(linked_content):
    root = words_root(parse_staf_content(linked_content))
    block = root.findall(f'.//{TEI}annotationBlock')[1]

    span_group = block.find(f'{TEI}spanGrp')
    assert span_group.get('type') == 'entities'
    assert [
        (span.get('from'), span.get('to'), span.get('type'), span.get('corresp'))
        for span in span_group
    ] == [('w6', 'w7', 'PER', 'e2')]
    assert span_group[0].text == 'Alice Muster'


def test_the_entities_of_written_mentions_are_a_taxonomy(linked_content):
    linked_content['entities']['e2']['wikidataId'] = 'Q42'
    root = words_root(parse_staf_content(linked_content))

    taxonomy = root.find(
        f'{TEI}teiHeader/{TEI}encodingDesc/{TEI}classDecl/{TEI}taxonomy'
    )
    # e1 is only mentioned in the redacted run, so it is left out.
    assert [
        (
            category.get(XML_ID),
            category.find(f'{TEI}catDesc/{TEI}gloss').text,
            category.find(f'{TEI}catDesc/{TEI}idno').text,
        )
        for category in taxonomy
    ] == [('e2', 'Alice Muster', 'Q42')]
    assert taxonomy.find(f'.//{TEI}idno').get('type') == 'Wikidata'
    header = root.find(f'{TEI}teiHeader')
    assert [child.tag.removeprefix(TEI) for child in header] == [
        'fileDesc',
        'encodingDesc',
        'profileDesc',
    ]


def test_a_mention_interrupted_by_another_word_is_two_spans(linked_content):
    # m3 moves to sg1, onto w2 and w4; w3 between them does not carry it.
    for word in linked_content['segments'][1]['words'][:2]:
        word['mentionId'] = None
    words = linked_content['segments'][0]['words']
    words[1]['mentionId'] = 'm3'
    words[3]['mentionId'] = 'm3'
    root = words_root(parse_staf_content(linked_content))

    spans = root.findall(f'.//{TEI}annotationBlock')[0].findall(f'.//{TEI}span')
    assert [(span.get('from'), span.get('to')) for span in spans] == [
        ('w2', 'w2'),
        ('w4', 'w4'),
    ]


def test_a_mention_with_a_redacted_word_is_not_written(linked_content):
    # m3 also covers w8, which is redacted.
    linked_content['segments'][1]['words'][2]['mentionId'] = 'm3'
    root = words_root(parse_staf_content(linked_content))

    assert root.find(f'.//{TEI}spanGrp') is None
    assert b'Alice Muster' not in exported(
        parse_staf_content(linked_content), export=export_to_iso_tei
    )


def test_export_to_tei_writes_no_entities(linked_content):
    root = parsed(parse_staf_content(linked_content))

    assert root.find(f'.//{TEI}encodingDesc') is None
    assert root.find(f'.//{TEI}spanGrp') is None
