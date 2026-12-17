# Changelog

## Unreleased

- **Breaking:** `export_to_txt`, `export_to_rtf` and `export_to_odt` no longer
  write a title and no longer take the `title` argument. `export_to_pdf` is
  unchanged.
- New export `export_to_qualcoder`: one line per segment with the speaker, the
  start time and the text, for linking the transcript to the recording in
  QualCoder.
- New export `export_to_tsv_words`: a tab-separated table with one row per word,
  its start and end time and its recognition score.
- `export_to_tei` no longer takes `layout`. The words layout is now the function
  `export_to_iso_tei`.
- `export_to_iso_tei` can be imported into EXMARaLDA, FOLKER and OrthoNormal. It
  also writes the linked entities and their mentions.
- Both TEI exports write a `gap` element in place of redacted words instead of
  the marker `[redacted]`.
- **Breaking:** line breaks in words, speaker names and entity names are rejected.

## 0.2.2 – 2026-12-15

- The format defines `language` as a BCP 47 language tag instead of an ISO 639-1
  code. Basic validations are added. Existing ISO 639-1 codes are valid tags.

## 0.2.1 – 2026-12-14

- The whisperX export writes the transcript's `model` as a top-level key, so it
  survives a round trip through `from_whisper`.

## 0.2.0 – 2026-12-14

- `parse_staf_content`, `from_whisper` and `Transcript` can be imported from
  `staf` directly.
- `from_whisper` raises `ValidationError` for a non-string `speaker` instead of
  `AttributeError`, and rejects a string or boolean `score` instead of
  converting it.

## 0.1.0 – 2026-12-11

- First release: the staf transcript format, its exports and the Whisper
  import.
