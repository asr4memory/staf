# The staf format

staf (Speech Transcript Annotation Format) is a JSON format for speech
transcripts. It holds everything Whisper and WhisperX produce, plus the data an
editor adds: stable ids, speakers with names and colours, named-entity mentions,
the entities they refer to, and redactions. `staf.format.schema` validates a
document; this text describes the format and the reasons for its rules.

## Document shape

```jsonc
{
  "format": "staf",             // identity: what readers match on
  "version": 1,                 // revision of the shape, an integer
  "language": "de",             // BCP 47 language tag, or null when unknown
  "model": "whisper-large-v3",  // the speech recognition model, or null
  "speakers": [
    { "id": "spk_1", "name": "Alice", "color": "#5b9bd5" }
  ],
  "entities": {
    "ent_1": { "name": "Angela Merkel", "type": "PER", "wikidataId": "Q567" }
  },
  "mentions": {
    "men_1": { "type": "PER", "score": 0.93, "entityId": "ent_1" }
  },
  "redactions": {
    "red_1": { "reason": "Names the employer", "start": null, "end": null }
  },
  "segments": [
    {
      "id": "seg_1", "start": 0.0, "end": 4.2, "speakerId": "spk_1",
      "words": [
        { "id": "wrd_1", "start": 0.0, "end": 0.3, "word": "Hi",
          "score": 1.0, "speakerId": "spk_1", "mentionId": null,
          "redactionId": null }
      ]
    }
  ]
}
```

Times are in seconds. Unknown keys are rejected at every level.

## Top-level fields

- **`format` and `version` are separate fields.** `format` states what kind of
  file this is, and `version` states which revision of its shape. A combined
  value such as `"staf-1"` would make a reader split the string before it can
  compare versions numerically.
- **`language`** is a [BCP 47](https://www.rfc-editor.org/info/bcp47) language
  tag or `null`. Use the shortest form: `"de"` rather than `"deu"`, with a region
  or script only where it matters, as in `"de-AT"` or `"sr-Latn"`. Validation
  requires a two- or three-letter language code, optionally followed by subtags
  separated by hyphens.
- **`model`** names the speech recognition model as a free-form string, such as
  `"whisper-large-v3"`, or is `null`.
- **`language` and `model`** are properties of the content, so they travel with
  the file. Both are optional with a `null` default, and both reject the empty
  string, so `null` is the only way of recording an unknown value.
- **Provenance** ("which program wrote this file") is not part of `format` or
  `version`. If it is needed, it becomes a field of its own.

## Speakers, segments and words

- **Speakers are a top-level list**, and segments and words refer to them
  through `speakerId`. A speaker is renamed in one place, keeps its colour, and
  can exist without being assigned to any segment. `speakerId` is `null` for a
  segment or word without a speaker.
- **A segment has at least one word**, and its `start` is not after its `end`.
- **Segments carry no `text` field.** Whisper stores a segment's text next to its
  words, which is a second copy of the same content that becomes wrong as soon
  as a word is edited. The words are the only representation of what was said; a
  reader that needs a segment's text joins the words with a space.
- **A word is never blank.** `word` contains at least one character that is not
  whitespace. The validator rejects a blank word instead of stripping it, and an
  accepted value is stored unchanged.
- **`score`** on a word is the recognition confidence in `[0, 1]`.

## Ids

Every speaker, segment, word, entity, mention and redaction has an id, and all
ids share one namespace: no two objects in a document have the same id. Ids are
stable: they identify an object across edits, and a program that creates a new
object gives it a new id. The position of a segment in the list is not its id.
`from_whisper` creates ids of the form `seg_<uuid>`, `wrd_<uuid>` and
`spk_<uuid>`; the format itself only requires non-empty strings.

## Mentions

A mention is one occurrence of a named entity: "Angela Merkel" said twice is two
mentions. Mentions live in the `mentions` map, keyed by mention id, and words
refer to them through `mentionId`.

- **Value shape:** `{ "type": "PER" | "ORG" | "LOC" | "DATE", "score": 0.93,
  "entityId": null }`.
- **`type`** is the category of the entity. It has the same name as `type` on an
  entity, because both hold a value from the same vocabulary.
- **`score`** is the confidence of the recognition model for the whole span, in
  `[0, 1]`, stored without filtering. Filtering by a threshold is a decision of
  the reader. The default is `1.0`, for mentions that no model produced.
- **A word belongs to at most one mention.** A mention of several words is a run
  of consecutive words with the same `mentionId`, and it may cross a segment
  boundary.
- **Every `mentionId` resolves** to an entry of the map, and **every mention is
  referenced** by at least one word. A program that removes the last word of a
  mention also removes the mention.

## Entities

An entity is one identity the transcript refers to: the person "Angela Merkel",
whom three mentions of that name and one mention of "Merkel" all refer to.
Entities live in the `entities` map, keyed by entity id, and mentions refer to
them through `entityId`. The scope of an entity is one transcript.

- **Value shape:** `{ "name": "Angela Merkel", "type": "PER" | "ORG" | "LOC",
  "wikidataId": "Q567" }`.
- **`name`** contains at least one character that is not whitespace.
- **`type` has no `DATE`.** A date has no identity, so a `DATE` mention is never
  linked to an entity.
- **`wikidataId`** is `Q` followed by digits without a leading zero, or `null`.
- **`entityId` on a mention may be `null`.** An unlinked mention is a legal,
  permanent state, not an unfinished one.
- **A linked mention has the type of its entity.** The type is stored on both, so
  a reader of a mention does not have to look up the entity, and the validator
  rejects a linked mention whose type differs from its entity's type.
- **No two entities share a `wikidataId`**, because two such entities would be
  one identity recorded twice. Any number of entities may have `null`.
- **No two entities share a name**, whatever their type. Names are compared
  exactly, so names that differ in case, whitespace or punctuation are different.
- **An entity may exist without mentions.** It keeps its name and Wikidata
  identifier when its last mention is removed or unlinked.

## Redactions

A redaction is a run of words that must not be published, with an optional
reason. Redactions live in the `redactions` map, keyed by redaction id, and words
refer to them through `redactionId`. Redactions and mentions are independent: a
word may carry both, one or neither, and a redaction may cover part of a
mention, a whole mention or several mentions.

- **Value shape:** `{ "reason": "Names the employer", "start": null, "end": null }`.
- **`reason`** is free text or `null`. The empty string is legal.
- **A word belongs to at most one redaction**, every `redactionId` resolves, and
  every redaction is referenced by at least one word.
- **The words of one redaction lie in one segment and are consecutive** in that
  segment's word list. The time range a redaction silences is derived from its
  words, and the range and the words only describe the same passage when the
  words form one uninterrupted run inside one segment.
- **The time range** of a redaction is the `start` of its first word and the
  `end` of its last word. `start` and `end` on the redaction override that range
  when they are set. They are set together or not at all, and `start` is not
  after `end`.
- **In the exports**, every exporter in `staf.export` except the staf export
  writes the marker `[redacted]` instead of the redacted words. The QualCoder
  export writes `(redacted)`, because brackets mark a speaker there, and the TEI
  exports write a `gap` element. The staf export writes the document unchanged,
  redactions included.
- **A redaction is not access control.** The redacted words remain in the
  document.

## Validation

Validation is strict for staf documents and lenient for Whisper input:

- **`parse_staf_content`** checks the whole document: types, value ranges,
  unknown keys, and the relations between ids described above. A document that
  violates any rule raises `pydantic.ValidationError`.
- **`from_whisper`** checks only the structure the conversion needs: a non-empty
  list of segments with numeric `start` and `end`, each with a non-empty list of
  words, and each word with text and numeric `start` and `end`, where `start` is
  not after `end`. Other keys are ignored, because Whisper and WhisperX output
  differ in the keys they write. Word timestamps are required. A `language` that
  the staf format rejects, such as `"english"`, is read as `null`.

## Versioning

`version` is `1`. A change that a reader of version 1 cannot read increases the
version. While the format is in its development phase, version 1 has received
additions that documents written before them do not satisfy; such documents fail
validation.
