import csv
import io

from staf.export import export_to_csv, export_to_tsv_words
from staf.format.schema import parse_staf_content


def rows(transcript):
    text = export_to_csv(transcript).decode('utf-8')
    return list(csv.reader(io.StringIO(text, newline='')))


def test_the_file_is_a_header_and_one_row_per_segment(export_transcript):
    assert rows(export_transcript) == [
        ['index', 'start', 'end', 'speaker', 'text'],
        ['1', '0.000', '4.200', 'Alice', 'Hi, wie geht es dir?'],
        ['2', '4.200', '7.900', 's2', 'Ich wohne [redacted]'],
        ['3', '8.500', '10.000', '', 'Aha, schön.'],
    ]


def test_lines_end_with_crlf(export_transcript):
    assert export_to_csv(export_transcript).startswith(
        b'index,start,end,speaker,text\r\n'
    )


def test_the_file_is_utf8_without_a_byte_order_mark(export_transcript):
    result = export_to_csv(export_transcript)

    assert result.startswith(b'index')
    assert 'schön.'.encode() in result


def test_a_text_with_a_comma_and_a_quotation_mark_is_quoted(export_content):
    export_content['segments'][2]['words'][0]['word'] = 'Er sagte "ja",'
    transcript = parse_staf_content(export_content)

    result = export_to_csv(transcript).decode('utf-8')

    assert '"Er sagte ""ja"", schön."' in result


def test_words_are_one_tab_separated_row_each(export_content):
    export_content['segments'][0]['words'][0]['score'] = 0.98
    rows = export_to_tsv_words(parse_staf_content(export_content)).decode('utf-8')

    assert rows.startswith(
        'WORD\tSTART\tEND\tSCORE\r\n'
        'Hi,\t00:00:00.000\t00:00:00.300\t0.98\r\n'
        'wie\t00:00:00.400\t00:00:01.000\t'
    )
    words = sum(len(segment['words']) for segment in export_content['segments'])
    assert rows.count('\r\n') == 1 + words


def test_each_redacted_word_is_a_marker_with_its_times_and_no_score(
    export_transcript,
):
    rows = export_to_tsv_words(export_transcript).decode('utf-8').splitlines()

    assert [row for row in rows if '[redacted]' in row] == [
        '[redacted]\t00:00:05.500\t00:00:06.200\t',
        '[redacted]\t00:00:06.300\t00:00:07.900\t',
    ]
    assert not any('Berlin' in row for row in rows)
