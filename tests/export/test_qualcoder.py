import re

import pytest

from staf.export import export_to_qualcoder
from staf.format.schema import parse_staf_content

# QualCoder's own patterns for [Name] and for a timestamp with milliseconds
# (github.com/ccbogel/QualCoder at bd6220f, speakers.py and code_av.py). With
# several identifiers selected, it finds the speaker anywhere in a line.
SPEAKER = re.compile(r'\[([^\]\r\n]{1,63})\]\s*')
TIMESTAMP = re.compile(r'#[0-9][0-9]:[0-9][0-9]:[0-9][0-9]\.[0-9]{1,3}#')


def exported(transcript):
    return export_to_qualcoder(transcript).decode('utf-8')


def test_one_line_per_segment(export_transcript):
    assert exported(export_transcript) == (
        '[Alice] #00:00:00.000# Hi, wie geht es dir?\n'
        '[s2] #00:00:04.200# Ich wohne (redacted)\n'
        '[no speaker] #00:00:08.500# Aha, schön.\n'
    )


def test_without_any_speaker_the_lines_have_no_label(export_content):
    for segment in export_content['segments']:
        segment['speakerId'] = None

    assert exported(parse_staf_content(export_content)).startswith(
        '#00:00:00.000# Hi, wie geht es dir?\n#00:00:04.200# '
    )


def test_a_pause_is_marked_in_whole_seconds_at_its_position(export_content):
    words = export_content['segments'][0]['words']
    # w2 ends at 1.0; the words after it start 2.5 s later.
    words[2].update(start=3.5, end=3.7)
    words[3].update(start=3.8, end=3.9)
    words[4].update(start=4.0, end=4.2)

    assert exported(parse_staf_content(export_content)).startswith(
        '[Alice] #00:00:00.000# Hi, wie <p2> geht es dir?\n'
    )


@pytest.mark.parametrize(
    ('name', 'expected'),
    [
        ('Alice [Mutter]', 'Alice (Mutter)'),
        ('Alice\nMeier', 'Alice Meier'),
        ('  ', 's1'),
        ('A' * 70, 'A' * 63),
        ('A' * 62 + ' B', 'A' * 62),
    ],
)
def test_a_speaker_name_is_written_as_qualcoder_recognizes_it(
    export_content, name, expected
):
    export_content['speakers'][0]['name'] = name
    first_line = exported(parse_staf_content(export_content)).splitlines()[0]

    assert SPEAKER.findall(first_line) == [expected]


def test_qualcoder_finds_one_speaker_and_one_timestamp_per_line(export_transcript):
    lines = exported(export_transcript).splitlines()

    assert [SPEAKER.findall(line) for line in lines] == [
        ['Alice'],
        ['s2'],
        ['no speaker'],
    ]
    assert all(len(TIMESTAMP.findall(line)) == 1 for line in lines)
