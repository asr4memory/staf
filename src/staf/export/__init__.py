"""Exporters from a Transcript to transcript and document formats.

Each exporter takes a Transcript and returns the file content as bytes. Text
formats are encoded as UTF-8, except RTF, which is ASCII. All arguments after
the transcript are keyword-only.

Every exporter except export_to_staf writes the marker [redacted] in place of
redacted words, or (redacted) in export_to_qualcoder; the TEI exports write a
gap element instead. A speaker appears by name, or by id when the name is empty.

The document exports (TXT, ODT, RTF and PDF) take one of three layouts:

- segments: one block per segment, with its start and end time and its text,
  and a speaker line wherever the speaker changes.
- turns: one block per speaker turn, that is, consecutive segments of the same
  speaker: a speaker line with the start time, then the joined text.
- text: the segment texts only, one paragraph each, without speakers or times.

An unknown layout raises ValueError. The PDF export also takes a title.
"""

from .csv_export import export_to_csv, export_to_tsv_words
from .entities import export_to_entities
from .maxqda import export_to_maxqda
from .ods import export_to_ods
from .odt import export_to_odt
from .ohd import export_to_ohd, export_to_ohd_ods
from .pdf import export_to_pdf
from .qualcoder import export_to_qualcoder
from .rtf import export_to_rtf
from .srt import export_to_srt
from .staf import export_to_staf
from .tei import export_to_iso_tei, export_to_tei
from .txt import export_to_txt
from .vtt import export_to_vtt, export_to_vtt_words
from .whisperx import export_to_whisperx

__all__ = [
    'export_to_csv',
    'export_to_entities',
    'export_to_iso_tei',
    'export_to_maxqda',
    'export_to_ods',
    'export_to_odt',
    'export_to_ohd',
    'export_to_ohd_ods',
    'export_to_pdf',
    'export_to_qualcoder',
    'export_to_rtf',
    'export_to_srt',
    'export_to_staf',
    'export_to_tei',
    'export_to_tsv_words',
    'export_to_txt',
    'export_to_vtt',
    'export_to_vtt_words',
    'export_to_whisperx',
]
