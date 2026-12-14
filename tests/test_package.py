import staf
from staf.format.schema import Transcript, parse_staf_content
from staf.format.whisper import from_whisper


def test_the_package_exposes_parsing_and_whisper_import():
    assert staf.parse_staf_content is parse_staf_content
    assert staf.from_whisper is from_whisper
    assert staf.Transcript is Transcript
