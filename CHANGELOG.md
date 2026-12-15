# Changelog

## Unreleased

- The format defines `language` as a BCP 47 language tag instead of an ISO 639-1
  code, so regional variants such as `de-AT` and languages without a two-letter
  code can be recorded. Existing ISO 639-1 codes are valid tags.
- `parse_staf_content` rejects a `language` that does not have the form of a
  language tag, such as `German` or `de_DE`. `from_whisper` treats such a value
  as unknown.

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
