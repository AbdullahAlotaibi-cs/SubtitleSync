from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
import re

_TIME = re.compile(r'^(\d+):(\d{2}):(\d{2})[,.](\d{3})$')
_ARROW = re.compile(r'^(\d+:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d+:\d{2}:\d{2}[,.]\d{3})(.*)$')

@dataclass(frozen=True)
class Cue:
    index: str
    start: float
    end: float
    text: str
    settings: str = ""

    @property
    def duration(self) -> float:
        return self.end - self.start

    def retimed(self, start: float, end: float) -> Cue:
        return replace(self, start=start, end=end)


def parse_time(value: str) -> float:
    match = _TIME.fullmatch(value.strip())
    if not match: raise ValueError(f"Invalid timestamp: {value}")
    h, m, s, ms = map(int, match.groups())
    if m >= 60 or s >= 60: raise ValueError(f"Invalid timestamp: {value}")
    return h*3600 + m*60 + s + ms/1000


def format_time(seconds: float) -> str:
    ms = max(0, int(seconds * 1000 + .5))
    h, remainder = divmod(ms, 3600000)
    m, remainder = divmod(remainder, 60000)
    s, ms = divmod(remainder, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def loads(content: str) -> list[Cue]:
    content = content.lstrip('\ufeff').replace('\r\n', '\n').replace('\r', '\n').strip('\n')
    cues: list[Cue] = []
    for block in re.split(r'\n[ \t]*\n+', content):
        if not block.strip(): continue
        lines = block.split('\n')
        if len(lines) < 3:
            raise ValueError(f"Malformed SRT block: {block[:70]!r}")
        index = lines[0].strip()
        match = _ARROW.fullmatch(lines[1].strip())
        if not match:
            raise ValueError(f"Invalid timing in cue {index}: {lines[1]!r}")
        start, end = parse_time(match[1]), parse_time(match[2])
        if end <= start:
            raise ValueError(f"Cue {index} ends before it starts.")
        if cues and start < cues[-1].start - .001:
            raise ValueError(f"Cue {index} is out of chronological order.")
        cues.append(Cue(index, start, end, '\n'.join(lines[2:]), match[3]))
    if not cues: raise ValueError("The SRT file contains no subtitles.")
    return cues


def read(path: str | Path) -> tuple[list[Cue], str]:
    raw = Path(path).read_bytes()
    # Decode only Unicode to avoid silently corrupting subtitles in an unknown encoding.
    encodings = ['utf-8-sig']
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')): encodings.insert(0, 'utf-16')
    for encoding in encodings:
        try:
            return loads(raw.decode(encoding)), encoding
        except UnicodeDecodeError:
            pass
    raise ValueError("Subtitle encoding is not UTF-8/UTF-16. Open it in Notepad and save as UTF-8, then retry (to protect its text).")


def dumps(cues: list[Cue]) -> str:
    return '\n\n'.join(f'{c.index}\n{format_time(c.start)} --> {format_time(c.end)}{c.settings}\n{c.text}' for c in cues) + '\n'


def write(path: str | Path, cues: list[Cue]) -> None:
    Path(path).write_text(dumps(cues), encoding='utf-8-sig', newline='\r\n')
