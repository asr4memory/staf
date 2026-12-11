import copy

import pytest

from staf.format.whisper import WhisperInputError, from_whisper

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


def rejected(content) -> WhisperInputError:
    with pytest.raises(WhisperInputError) as excinfo:
        from_whisper(content)
    return excinfo.value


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
    assert rejected(content).code == 'not-an-object'


@pytest.mark.parametrize('content', [{}, {'segments': []}, {'segments': {}}])
def test_content_without_a_non_empty_segment_list_is_rejected(content):
    assert rejected(content).code == 'no-segments'


def test_a_segment_that_is_not_an_object_is_rejected_with_its_position():
    content = whisperx_content()
    content['segments'].append('not a segment')

    error = rejected(content)

    assert (error.code, error.segment, error.word) == ('segment-not-an-object', 2, None)


@pytest.mark.parametrize(
    'change',
    [
        lambda segment: segment.pop('start'),
        lambda segment: segment.update(end=True),
        lambda segment: segment.update(start='0.46'),
    ],
    ids=['missing', 'boolean', 'string'],
)
def test_a_segment_without_numeric_timestamps_is_rejected(change):
    content = whisperx_content()
    change(content['segments'][0])

    error = rejected(content)

    assert (error.code, error.segment) == ('segment-timestamps', 1)


@pytest.mark.parametrize('words', [None, []], ids=['missing', 'empty'])
def test_a_segment_without_a_non_empty_word_list_is_rejected(words):
    content = whisperx_content()
    content['segments'][0]['words'] = words

    error = rejected(content)

    assert (error.code, error.segment) == ('no-words', 1)


def test_a_word_that_is_not_an_object_is_rejected_with_its_position():
    content = whisperx_content()
    content['segments'][0]['words'][1] = 'thank'

    error = rejected(content)

    assert (error.code, error.segment, error.word) == ('word-not-an-object', 1, 2)


@pytest.mark.parametrize('text', [None, '  '], ids=['missing', 'blank'])
def test_a_word_without_text_is_rejected(text):
    content = whisperx_content()
    content['segments'][0]['words'][2]['word'] = text

    error = rejected(content)

    assert (error.code, error.segment, error.word) == ('word-text', 1, 3)


@pytest.mark.parametrize(
    'change',
    [
        lambda word: word.pop('start'),
        lambda word: word.update(end='0.58'),
        lambda word: word.update(start=False),
    ],
    ids=['missing', 'string', 'boolean'],
)
def test_a_word_without_numeric_timestamps_is_rejected(change):
    content = whisperx_content()
    change(content['segments'][0]['words'][1])

    error = rejected(content)

    assert (error.code, error.segment, error.word) == ('word-timestamps', 1, 2)


def test_a_word_starting_after_it_ends_is_rejected():
    content = whisperx_content()
    content['segments'][0]['words'][0].update(start=0.6, end=0.46)

    error = rejected(content)

    assert (error.code, error.segment, error.word) == ('word-start-after-end', 1, 1)


def test_the_message_names_the_position():
    content = whisperx_content()
    content['segments'][0]['words'][2]['word'] = ''

    assert str(rejected(content)) == 'Word 3 in segment 1 must have text.'


def test_the_error_is_a_value_error():
    with pytest.raises(ValueError):
        from_whisper({})
