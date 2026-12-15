from staf.format.schema import parse_staf_content
from staf.format.whisper import from_whisper


def whisper_input():
    return {
        'segments': [
            {
                'start': 14,
                'end': 20.5,
                'text': 'My transcript is fine.',
                'speaker': 'SPEAKER_01',
                'words': [
                    {
                        'start': 14,
                        'end': 14.5,
                        'word': 'My',
                        'speaker': 'SPEAKER_01',
                        'score': 0.5,
                    },
                    {
                        'start': 15,
                        'end': 17,
                        'word': 'transcript',
                        # no score, no speaker
                    },
                ],
            }
        ]
    }


def test_adds_format_and_version():
    result = from_whisper(whisper_input())
    assert result.format == 'staf'
    assert result.version == 1


def test_returns_validated_transcript():
    # from_whisper returns a Transcript that re-dumps to conforming content.
    result = from_whisper(whisper_input())
    parse_staf_content(result.model_dump())


def test_mints_unique_prefixed_ids():
    result = from_whisper(whisper_input())
    segment = result.segments[0]
    ids = [segment.id, *(w.id for w in segment.words)]
    assert segment.id.startswith('seg_')
    assert all(w.id.startswith('wrd_') for w in segment.words)
    assert all(s.id.startswith('spk_') for s in result.speakers)
    assert len(set(ids)) == len(ids)


def test_builds_speakers_and_maps_refs():
    result = from_whisper(whisper_input())
    assert [s.name for s in result.speakers] == ['SPEAKER_01']
    speaker = result.speakers[0]
    assert speaker.color == '#5b9bd5'
    assert result.segments[0].speakerId == speaker.id
    assert result.segments[0].words[0].speakerId == speaker.id


def test_word_inherits_segment_speaker_when_unlabelled():
    result = from_whisper(whisper_input())
    speaker = result.speakers[0]
    # Second word had no speaker; it inherits the segment's.
    assert result.segments[0].words[1].speakerId == speaker.id


def test_defaults_missing_word_score():
    result = from_whisper(whisper_input())
    assert result.segments[0].words[1].score == 1.0


def test_initializes_ner_fields_to_none():
    # NER fields are never present in Whisper input; words start unlinked and
    # the mentions list empty, both filled later by the NER service.
    result = from_whisper(whisper_input())
    assert result.mentions == {}
    for word in result.segments[0].words:
        assert word.mentionId is None


def test_initializes_redaction_fields_to_none():
    # Whisper input never carries redactions, so a converted document holds
    # an empty map and no word links.
    result = from_whisper(whisper_input())
    assert result.redactions == {}
    for word in result.segments[0].words:
        assert word.redactionId is None


def test_empty_speaker_becomes_no_speaker():
    content = whisper_input()
    content['segments'][0]['speaker'] = ''
    for word in content['segments'][0]['words']:
        word['speaker'] = '   '
    result = from_whisper(content)
    assert result.speakers == []
    assert result.segments[0].speakerId is None
    assert all(w.speakerId is None for w in result.segments[0].words)


def test_collects_speaker_from_words_only():
    content = whisper_input()
    del content['segments'][0]['speaker']
    content['segments'][0]['words'][0]['speaker'] = 'Bob'
    result = from_whisper(content)
    assert [s.name for s in result.speakers] == ['Bob']


def test_distinct_speakers_sorted_and_coloured():
    content = whisper_input()
    content['segments'][0]['speaker'] = 'Zoe'
    content['segments'][0]['words'][0]['speaker'] = 'Zoe'
    content['segments'][0]['words'][1]['speaker'] = 'Amy'
    result = from_whisper(content)
    assert [s.name for s in result.speakers] == ['Amy', 'Zoe']
    assert [s.color for s in result.speakers] == ['#5b9bd5', '#70ad47']


def test_drops_unknown_whisper_keys():
    content = whisper_input()
    content['word_segments'] = [{'anything': True}]
    result = from_whisper(content)  # would fail validation if kept
    assert 'word_segments' not in result.model_dump()


def test_carries_the_whisper_language_into_the_content():
    content = whisper_input()
    content['language'] = 'en'
    result = from_whisper(content)
    assert result.language == 'en'


def test_language_is_none_when_the_whisper_input_has_none():
    result = from_whisper(whisper_input())
    assert result.language is None


def test_language_is_none_when_the_whisper_language_is_not_a_string():
    content = whisper_input()
    content['language'] = ['en']
    result = from_whisper(content)
    assert result.language is None


def test_carries_the_whisper_model_into_the_content():
    content = whisper_input()
    content['model'] = 'whisper-large-v3'
    result = from_whisper(content)
    assert result.model == 'whisper-large-v3'


def test_model_is_none_when_the_whisper_input_has_none():
    result = from_whisper(whisper_input())
    assert result.model is None


def test_model_is_none_when_the_whisper_model_is_not_a_string():
    content = whisper_input()
    content['model'] = ['whisper-large-v3']
    result = from_whisper(content)
    assert result.model is None


def test_language_is_none_when_the_whisper_language_is_blank():
    content = whisper_input()
    content['language'] = '  '
    result = from_whisper(content)
    assert result.language is None


def test_language_is_none_when_the_whisper_language_is_malformed():
    content = whisper_input()
    content['language'] = 'english'
    result = from_whisper(content)
    assert result.language is None


def test_model_is_none_when_the_whisper_model_is_blank():
    content = whisper_input()
    content['model'] = '  '
    result = from_whisper(content)
    assert result.model is None


def test_strips_surrounding_whitespace_from_language_and_model():
    content = whisper_input()
    content['language'] = ' en '
    content['model'] = ' whisper-large-v3 '
    result = from_whisper(content)
    assert result.language == 'en'
    assert result.model == 'whisper-large-v3'


def test_drops_the_whisper_segment_text():
    result = from_whisper(whisper_input())
    assert 'text' not in result.model_dump()['segments'][0]
