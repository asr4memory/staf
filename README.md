# staf

staf (Speech Transcript Annotation Format) is a JSON format for speech
transcripts with word-level timestamps, speakers, named entities and
redactions. This package contains the format's schema and exporters to common
transcript and document formats.

The documentation, with the API reference, is at
<https://asr4memory.github.io/staf/>.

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

The exporters write CSV, MAXQDA, ODS, ODT, PDF, QualCoder, RTF, SRT, TEI, TSV,
TXT, WebVTT, WhisperX JSON and staf.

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

## Format

[The staf format](https://asr4memory.github.io/staf/format/) describes the
format and the reasons for its rules.

## Licence

staf is licensed under the GNU Affero General Public License, version 3 or
later. The bundled Noto fonts are licensed under the SIL Open Font License.
