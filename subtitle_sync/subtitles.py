"""Common interface for SRT and ASS; keep the original ASS event formatting."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from . import ass, srt
from .srt import Cue

SUBTITLE_EXTENSIONS=frozenset({'.srt','.ass'})

@dataclass(frozen=True)
class SubtitleDocument:
    extension: str
    cues: list[Cue]
    ass_document: ass.ASSDocument|None=None
    encoding: str='utf-8-sig'

    @property
    def protected_count(self)->int:
        return self.ass_document.protected_count if self.ass_document is not None else 0

    def to_bytes(self,cues:list[Cue])->bytes:
        if self.ass_document is not None:
            return self.ass_document.render(cues).encode(self.encoding)
        return srt.dumps(cues).replace('\n','\r\n').encode('utf-8-sig')

    def write(self,path:str|Path,cues:list[Cue])->None:
        p=Path(path)
        if p.suffix.lower()!=self.extension:raise ValueError(f'Save this subtitle using the {self.extension} extension.')
        p.write_bytes(self.to_bytes(cues))


def read(path:str|Path)->SubtitleDocument:
    p=Path(path);extension=p.suffix.lower()
    if extension=='.srt':
        cues,encoding=srt.read(p)
        return SubtitleDocument(extension,cues,encoding=encoding)
    if extension=='.ass':
        raw=p.read_bytes()
        if raw.startswith(b'\xff\xfe'):encoding='utf-16-le'
        elif raw.startswith(b'\xfe\xff'):encoding='utf-16-be'
        elif raw.startswith(b'\xef\xbb\xbf'):encoding='utf-8-sig'
        else:encoding='utf-8'
        try:content=raw.decode(encoding)
        except UnicodeDecodeError as exc:raise ValueError('ASS subtitle encoding is not UTF-8/UTF-16. Save a UTF-8 copy in Notepad first.') from exc
        document=ass.loads(content)
        return SubtitleDocument(extension,document.cues,document,encoding)
    raise ValueError('Supported subtitle formats are .srt and .ass.')
