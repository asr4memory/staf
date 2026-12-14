# staf

staf (Speech Transcript Annotation Format) is a JSON format for speech
transcripts with word-level timestamps, speakers, named entities and
redactions. This package contains the format's schema and exporters to common
transcript and document formats.

## Installation

```sh
pip install staf
```

The PDF export requires WeasyPrint, which is an optional dependency:

```sh
pip install staf[pdf]
```

## Usage

### Exporting a staf transcript

`parse_staf_content` validates a staf document and returns a `Transcript`.
Each exporter in `staf.export` takes a `Transcript` and returns the file
content as bytes:

```python
import json

from staf import parse_staf_content
from staf.export import export_to_srt

with open('interview.json') as file:
    transcript = parse_staf_content(json.load(file))

with open('interview.srt', 'wb') as file:
    file.write(export_to_srt(transcript))
```

The exporters write CSV, MAXQDA, ODS, ODT, PDF, RTF, SRT, TEI, TXT, WebVTT,
WhisperX JSON and staf.

### Importing Whisper output

`from_whisper` converts Whisper or WhisperX output with word timestamps to a
`Transcript`:

```python
from staf import from_whisper

with open('whisperx.json') as file:
    transcript = from_whisper(json.load(file))
```

For invalid input, `parse_staf_content` and `from_whisper` raise
`pydantic.ValidationError`, which lists every problem with its location. One
exception: in a staf document, a problem with how the parts refer to each
other, such as an unknown speaker id, is reported only once every field is
valid, and only the first such problem.

## Classes

| Class | What it is |
| --- | --- |
| `staf.Transcript` | A staf document as a Pydantic model, with fields that mirror the JSON |

## Functions

| Function | What it does |
| --- | --- |
| `staf.parse_staf_content` | Validates a staf document and returns a `Transcript` |
| `staf.from_whisper` | Converts Whisper or WhisperX output to a `Transcript` |
| `staf.export.export_to_csv` | CSV, one row per segment |
| `staf.export.export_to_entities` | JSON with the linked entities and the timecodes of their mentions |
| `staf.export.export_to_maxqda` | Tab-separated text for the import into MAXQDA |
| `staf.export.export_to_ods` | OpenDocument spreadsheet, one row per segment |
| `staf.export.export_to_odt` | OpenDocument text |
| `staf.export.export_to_ohd` | Tab-separated text for the import into Oral-History.Digital |
| `staf.export.export_to_ohd_ods` | The same as an OpenDocument spreadsheet |
| `staf.export.export_to_pdf` | PDF/A-2a; needs `staf[pdf]` |
| `staf.export.export_to_rtf` | Rich Text Format |
| `staf.export.export_to_srt` | SubRip, one block per segment |
| `staf.export.export_to_staf` | The staf document, unredacted |
| `staf.export.export_to_tei` | TEI XML |
| `staf.export.export_to_txt` | Plain text |
| `staf.export.export_to_vtt` | WebVTT, one cue per segment |
| `staf.export.export_to_vtt_words` | WebVTT, one cue per word |
| `staf.export.export_to_whisperx` | WhisperX JSON with word timings |

## Format

[docs/format.md](docs/format.md) describes the staf format and the reasons
for its rules.

## Licence

staf is licensed under the GNU Affero General Public License, version 3 or
later. The bundled Noto fonts are licensed under the SIL Open Font License.
