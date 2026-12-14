"""The staf transcript format and its exports.

parse_staf_content reads a staf document and from_whisper converts Whisper or
WhisperX output; both return a Transcript. The exporters are in staf.export.
"""

from staf.format.schema import Transcript, parse_staf_content
from staf.format.whisper import from_whisper

__all__ = ['Transcript', 'from_whisper', 'parse_staf_content']
