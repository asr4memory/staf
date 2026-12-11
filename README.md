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

A `Transcript` is read either from a staf document or from Whisper or WhisperX
output with word timestamps:

```python
import json

from staf.format.schema import parse_staf_content
from staf.format.whisper import from_whisper

with open('staf.json') as file:
    transcript = parse_staf_content(json.load(file))

with open('whisperx.json') as file:
    transcript = from_whisper(json.load(file))
```

For invalid input, both functions raise `pydantic.ValidationError`, which lists
every problem with its location.

Each exporter in `staf.export` takes a `Transcript` and returns the file
content as bytes:

```python
from staf.export import export_to_srt

with open('interview.srt', 'wb') as file:
    file.write(export_to_srt(transcript))
```

The exporters write CSV, MAXQDA, ODS, ODT, PDF, RTF, SRT, TEI, TXT, WebVTT,
WhisperX JSON and staf.

## Licence

staf is licensed under the GNU Affero General Public License, version 3 or
later. The bundled Noto fonts are licensed under the SIL Open Font License.
