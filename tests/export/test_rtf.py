from staf.export import export_to_rtf
from staf.format.schema import parse_staf_content


def exported(transcript):
    return export_to_rtf(transcript, layout='turns').decode('ascii')


def exported_with_word(content, word):
    content['segments'][2]['words'][0]['word'] = word
    return exported(parse_staf_content(content))


def test_the_file_is_an_rtf_group(export_transcript):
    text = exported(export_transcript)

    assert text.startswith('{\\rtf1\\ansi')
    assert text.endswith('}\n')


def test_bold_and_italic_spans_are_groups(export_transcript):
    text = exported(export_transcript)

    assert '{\\b Alice:} {\\i [00:00:00]}\\par}' in text


def test_non_ascii_characters_are_written_as_signed_utf16_units(export_content):
    text = exported_with_word(export_content, 'ü 中 한 😀')

    # 한 is U+D55C, above 32767, so its value is negative. 😀 is U+1F600,
    # written as the surrogates U+D83D and U+DE00.
    assert '\\u252? \\u20013? \\u-10916? \\u-10179?\\u-8704?' in text


def test_rtf_control_characters_are_escaped(export_content):
    assert 'a\\\\b \\{c\\}' in exported_with_word(export_content, 'a\\b {c}')
