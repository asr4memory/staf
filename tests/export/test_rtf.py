from staf.export import export_to_rtf


def exported(transcript, title='T'):
    return export_to_rtf(transcript, title=title, layout='turns').decode('ascii')


def test_the_file_is_an_rtf_group_with_the_title(export_transcript):
    text = exported(export_transcript, title='Interview')

    assert text.startswith('{\\rtf1\\ansi')
    assert text.endswith('}\n')
    assert '\\b\\fs32 Interview\\par}' in text


def test_bold_and_italic_spans_are_groups(export_transcript):
    text = exported(export_transcript)

    assert '{\\b Alice:} {\\i [00:00:00]}\\par}' in text


def test_non_ascii_characters_are_written_as_signed_utf16_units(export_transcript):
    text = exported(export_transcript, title='ü 中 한 😀')

    # 한 is U+D55C, above 32767, so its value is negative. 😀 is U+1F600,
    # written as the surrogates U+D83D and U+DE00.
    assert '\\u252? \\u20013? \\u-10916? \\u-10179?\\u-8704?' in text


def test_rtf_control_characters_are_escaped(export_transcript):
    assert 'a\\\\b \\{c\\}' in exported(export_transcript, title='a\\b {c}')
