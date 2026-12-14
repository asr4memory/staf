import copy

import pytest
from pydantic import ValidationError

from staf.format.whisper import from_whisper

WHISPERX_CONTENT = {
    'language': 'en',
    'segments': [
        {
            'start': 0.46,
            'end': 1.54,
            'text': 'Yes, thank you.',
            'speaker': 'SPEAKER_00',
            'words': [
                {
                    'word': 'Yes,',
                    'start': 0.46,
                    'end': 0.58,
                    'speaker': 'SPEAKER_00',
                    'score': 0.996576,
                    'score_log': -0.010289878584444523,
                },
                {
                    'word': 'thank',
                    'start': 0.62,
                    'end': 0.82,
                    'speaker': 'SPEAKER_00',
                    'score': 0.991234,
                    'score_log': -0.043201837539672852,
                },
                {
                    'word': 'you.',
                    'start': 0.84,
                    'end': 0.96,
                    'speaker': 'SPEAKER_00',
                    'score': 0.998102,
                    'score_log': -0.005341018363833427,
                },
            ],
        }
    ],
    'word_segments': [{'word': 'Yes,', 'start': 0.46, 'end': 0.58}],
}

WHISPER_CONTENT = {
    'text': 'Hello world',
    'language': 'en',
    'segments': [
        {
            'id': 0,
            'seek': 0,
            'start': 0,
            'end': 1,
            'text': 'Hello world',
            'tokens': [50364, 2425, 1002, 50414],
            'temperature': 0.0,
            'avg_logprob': -0.27,
            'compression_ratio': 0.71,
            'no_speech_prob': 0.02,
            'words': [
                {'word': 'Hello', 'start': 0, 'end': 0.5, 'probability': 0.97},
                {'word': 'world', 'start': 0.5, 'end': 1, 'probability': 0.99},
            ],
        }
    ],
}


def whisperx_content():
    return copy.deepcopy(WHISPERX_CONTENT)


def error_locations(content) -> list[tuple]:
    """The location of every problem found in content."""
    with pytest.raises(ValidationError) as excinfo:
        from_whisper(content)
    return [error['loc'] for error in excinfo.value.errors()]


def test_whisperx_output_with_speakers_and_scores_is_accepted():
    transcript = from_whisper(whisperx_content())

    assert [word.word for word in transcript.segments[0].words] == [
        'Yes,',
        'thank',
        'you.',
    ]


def test_plain_whisper_output_with_word_timestamps_is_accepted():
    transcript = from_whisper(copy.deepcopy(WHISPER_CONTENT))

    assert len(transcript.segments[0].words) == 2


@pytest.mark.parametrize('content', [[], 'text', 42, None])
def test_content_that_is_not_an_object_is_rejected(content):
    assert error_locations(content) == [()]


@pytest.mark.parametrize('content', [{}, {'segments': []}, {'segments': {}}])
def test_content_without_a_non_empty_segment_list_is_rejected(content):
    assert error_locations(content) == [('segments',)]


def test_a_segment_that_is_not_an_object_is_rejected():
    content = whisperx_content()
    content['segments'].append('not a segment')

    assert error_locations(content) == [('segments', 1)]


@pytest.mark.parametrize(
    ('change', 'field'),
    [
        (lambda segment: segment.pop('start'), 'start'),
        (lambda segment: segment.update(end=True), 'end'),
        (lambda segment: segment.update(start='0.46'), 'start'),
    ],
    ids=['missing', 'boolean', 'string'],
)
def test_a_segment_without_numeric_timestamps_is_rejected(change, field):
    content = whisperx_content()
    change(content['segments'][0])

    assert error_locations(content) == [('segments', 0, field)]


@pytest.mark.parametrize('words', [None, []], ids=['missing', 'empty'])
def test_a_segment_without_a_non_empty_word_list_is_rejected(words):
    content = whisperx_content()
    content['segments'][0]['words'] = words

    assert error_locations(content) == [('segments', 0, 'words')]


def test_a_word_that_is_not_an_object_is_rejected():
    content = whisperx_content()
    content['segments'][0]['words'][1] = 'thank'

    assert error_locations(content) == [('segments', 0, 'words', 1)]


@pytest.mark.parametrize('text', [None, '', '  '], ids=['missing', 'empty', 'blank'])
def test_a_word_without_text_is_rejected(text):
    content = whisperx_content()
    content['segments'][0]['words'][2]['word'] = text

    assert error_locations(content) == [('segments', 0, 'words', 2, 'word')]


@pytest.mark.parametrize(
    ('change', 'field'),
    [
        (lambda word: word.pop('start'), 'start'),
        (lambda word: word.update(end='0.58'), 'end'),
        (lambda word: word.update(start=False), 'start'),
    ],
    ids=['missing', 'string', 'boolean'],
)
def test_a_word_without_numeric_timestamps_is_rejected(change, field):
    content = whisperx_content()
    change(content['segments'][0]['words'][1])

    assert error_locations(content) == [('segments', 0, 'words', 1, field)]


def test_a_word_starting_after_it_ends_is_rejected():
    content = whisperx_content()
    content['segments'][0]['words'][0].update(start=0.6, end=0.46)

    assert error_locations(content) == [('segments', 0, 'words', 0)]


def test_every_problem_is_reported():
    content = whisperx_content()
    content['segments'][0]['words'][0]['word'] = ''
    del content['segments'][0]['words'][2]['end']

    assert error_locations(content) == [
        ('segments', 0, 'words', 0, 'word'),
        ('segments', 0, 'words', 2, 'end'),
    ]


@pytest.mark.parametrize('speaker', [5, True, ['SPEAKER_00']])
def test_a_segment_speaker_that_is_not_a_string_is_rejected(speaker):
    content = whisperx_content()
    content['segments'][0]['speaker'] = speaker

    assert error_locations(content) == [('segments', 0, 'speaker')]


@pytest.mark.parametrize('speaker', [5, True, ['SPEAKER_00']])
def test_a_word_speaker_that_is_not_a_string_is_rejected(speaker):
    content = whisperx_content()
    content['segments'][0]['words'][1]['speaker'] = speaker

    assert error_locations(content) == [('segments', 0, 'words', 1, 'speaker')]


def test_a_null_speaker_is_accepted_as_no_speaker():
    content = whisperx_content()
    content['segments'][0]['speaker'] = None
    for word in content['segments'][0]['words']:
        word['speaker'] = None

    assert from_whisper(content).speakers == []


@pytest.mark.parametrize('score', ['0.9', True, None, -0.1, 1.1], ids=str)
def test_a_word_score_that_is_not_a_number_from_0_to_1_is_rejected(score):
    content = whisperx_content()
    content['segments'][0]['words'][1]['score'] = score

    assert error_locations(content) == [('segments', 0, 'words', 1, 'score')]
