# staf

staf (Speech Transcript Annotation Format) is a JSON format for speech
transcripts with word-level timestamps, speakers, named entities and
redactions. The `staf` Python package validates staf documents, converts
Whisper and WhisperX output, and exports transcripts to CSV, MAXQDA, ODS, ODT,
Oral-History.Digital, PDF, QualCoder, RTF, SRT, TEI, TSV, TXT, WebVTT and
WhisperX JSON.

## Installation

```sh
pip install staf
```

The PDF export needs WeasyPrint, an optional dependency:

```sh
pip install staf[pdf]
```

## Example

```python
import json

from staf import parse_staf_content
from staf.export import export_to_srt

with open('interview.json') as file:
    transcript = parse_staf_content(json.load(file))

with open('interview.srt', 'wb') as file:
    file.write(export_to_srt(transcript))
```

## Where to go next

- [The staf format](format.md) describes the document and the reasons for its
  rules.
- [The API reference](reference.md) lists every class and function, with its
  signature and what it does.
- The source code is on [GitHub](https://github.com/asr4memory/staf), and the
  package is on [PyPI](https://pypi.org/project/staf/).
