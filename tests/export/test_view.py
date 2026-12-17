from staf.export import view
from staf.format.schema import Segment, Transcript, Word


def _segment(segment_id, *words):
    """words are (id, start, end, redactionId) tuples."""
    return Segment(
        id=segment_id,
        start=words[0][1],
        end=words[-1][2],
        words=[
            Word(id=i, start=s, end=e, word=i.upper(), score=1.0, redactionId=r)
            for i, s, e, r in words
        ],
    )


def _transcript(*segments):
    redaction_ids = {
        word.redactionId
        for segment in segments
        for word in segment.words
        if word.redactionId is not None
    }
    return Transcript(
        format='staf',
        version=1,
        speakers=[],
        entities={},
        redactions={r: {} for r in redaction_ids},
        segments=list(segments),
    )


def test_a_word_that_is_not_redacted_is_a_word():
    segment = _segment('sg1', ('a', 0.0, 1.0, None))

    assert view.items(segment) == [view.Word('A', 'a', 0.0, 1.0)]


def test_a_run_of_one_redaction_is_one_redaction_spanning_the_run():
    segment = _segment(
        'sg1',
        ('a', 0.0, 1.0, None),
        ('b', 1.0, 2.0, 'r1'),
        ('c', 2.5, 3.0, 'r1'),
        ('d', 3.0, 4.0, None),
    )

    assert view.items(segment) == [
        view.Word('A', 'a', 0.0, 1.0),
        view.Redaction('r1', 'b', 1.0, 3.0),
        view.Word('D', 'd', 3.0, 4.0),
    ]


def test_adjacent_redactions_are_one_redaction_each():
    segment = _segment('sg1', ('a', 0.0, 1.0, 'r1'), ('b', 1.0, 2.0, 'r2'))

    assert view.items(segment) == [
        view.Redaction('r1', 'a', 0.0, 1.0),
        view.Redaction('r2', 'b', 1.0, 2.0),
    ]


def test_a_gap_below_the_threshold_is_no_pause():
    transcript = _transcript(
        _segment('sg1', ('a', 0.0, 1.0, None), ('b', 2.9, 3.0, None))
    )

    assert view.items_with_pauses(transcript) == [
        [view.Word('A', 'a', 0.0, 1.0), view.Word('B', 'b', 2.9, 3.0)]
    ]


def test_a_gap_at_the_threshold_is_a_pause():
    transcript = _transcript(
        _segment('sg1', ('a', 0.0, 1.0, None), ('b', 3.0, 4.0, None))
    )

    assert view.items_with_pauses(transcript) == [
        [
            view.Word('A', 'a', 0.0, 1.0),
            view.Pause(1.0, 3.0),
            view.Word('B', 'b', 3.0, 4.0),
        ]
    ]


def test_a_pause_between_segments_starts_the_later_segment():
    transcript = _transcript(
        _segment('sg1', ('a', 0.0, 1.0, None)),
        _segment('sg2', ('b', 4.0, 5.0, None)),
    )

    assert view.items_with_pauses(transcript) == [
        [view.Word('A', 'a', 0.0, 1.0)],
        [view.Pause(1.0, 4.0), view.Word('B', 'b', 4.0, 5.0)],
    ]


def test_a_gap_within_a_redaction_is_no_pause():
    transcript = _transcript(
        _segment('sg1', ('a', 0.0, 1.0, 'r1'), ('b', 5.0, 6.0, 'r1'))
    )

    assert view.items_with_pauses(transcript) == [[view.Redaction('r1', 'a', 0.0, 6.0)]]


def test_a_pause_after_a_redaction_is_measured_from_its_last_word():
    transcript = _transcript(
        _segment(
            'sg1',
            ('a', 0.0, 1.0, 'r1'),
            ('b', 1.0, 2.0, 'r1'),
            ('c', 4.5, 5.0, None),
        )
    )

    assert view.items_with_pauses(transcript) == [
        [
            view.Redaction('r1', 'a', 0.0, 2.0),
            view.Pause(2.0, 4.5),
            view.Word('C', 'c', 4.5, 5.0),
        ]
    ]
