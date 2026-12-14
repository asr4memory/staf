from staf.export.words import segment_text
from staf.format.schema import Segment, Word


def _segment(*words):
    return Segment(
        id='sg1',
        start=0.0,
        end=float(len(words)),
        words=[
            Word(id=f'w{i}', start=i, end=i + 1, word=text, score=1.0, redactionId=r)
            for i, (text, r) in enumerate(words)
        ],
    )


def test_words_are_joined_with_one_space():
    segment = _segment(('Hi,', None), ('du.', None))

    assert segment_text(segment) == 'Hi, du.'


def test_a_run_of_one_redaction_is_one_marker():
    segment = _segment(('Ich', None), ('in', 'r1'), ('Berlin.', 'r1'), ('ja', None))

    assert segment_text(segment) == 'Ich [redacted] ja'


def test_adjacent_redactions_are_one_marker_each():
    segment = _segment(('Anna', 'r1'), ('Berlin', 'r2'))

    assert segment_text(segment) == '[redacted] [redacted]'
