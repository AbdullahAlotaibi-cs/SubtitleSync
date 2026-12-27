"""Lossless ASS editing: preserve original lines except eligible event timestamps."""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
import re
from .srt import Cue

_TIMESTAMP = re.compile(r'^(\d+):(\d{2}):(\d{2})\.(\d{2})$')
_EVENT = re.compile(r'^(\s*Dialogue\s*:\s*)(.*)$', re.IGNORECASE)
_SECTION = re.compile(r'^\s*\[([^\]]+)\]\s*$')
_FORMAT = re.compile(r'^\s*Format\s*:\s*(.*)$', re.IGNORECASE)
# Anime subtitles commonly mix spoken lines, signs, lyrics and screen effects.
_STYLE_SKIP = re.compile(r'(^|[^a-z])(?:signs?|typeset(?:ting)?|karaoke|lyrics?|song|opening|ending|credits?|op|ed)(?:[^a-z]|$)', re.IGNORECASE)
_TIMED_EFFECT = re.compile(r'\\(?:k[oft]?\s*\d+|t\s*\(|move\s*\(|fad(?:e)?\s*\(|p\s*[1-9]\d*|pos\s*\()', re.IGNORECASE)


def parse_time(raw: str) -> float:
    m = _TIMESTAMP.fullmatch(raw.strip())
    if not m: raise ValueError(f'Invalid ASS timestamp: {raw!r}')
    h, mi, s, cs = map(int, m.groups())
    if mi >= 60 or s >= 60: raise ValueError(f'Invalid ASS timestamp: {raw!r}')
    return h*3600+mi*60+s+cs/100


def format_time(seconds: float) -> str:
    ticks=max(0,int(seconds*100+.5))
    h, remain=divmod(ticks,360000);mi,remain=divmod(remain,6000);s,cs=divmod(remain,100)
    return f'{h}:{mi:02d}:{s:02d}.{cs:02d}'


def _preserve_space(original: str, new: str) -> str:
    return original[:len(original)-len(original.lstrip())]+new+original[len(original.rstrip()):]


@dataclass(frozen=True)
class Event:
    line_index: int
    prefix: str
    fields: tuple[str, ...]
    start_index: int
    end_index: int
    line_ending: str
    cue: Cue


@dataclass(frozen=True)
class ASSDocument:
    lines: tuple[str, ...]
    events: tuple[Event, ...]
    protected_count: int

    @property
    def cues(self) -> list[Cue]:
        return [e.cue for e in self.events]

    def render(self, cues: list[Cue]) -> str:
        if len(cues)!=len(self.events): raise ValueError('ASS cue count does not match original file.')
        lines=list(self.lines)
        for event,cue in zip(self.events,cues):
            original=event.cue
            if cue.index != original.index or cue.text != original.text:
                raise ValueError('ASS cue identity or subtitle text was changed unexpectedly.')
            if abs(cue.start-original.start)<.005 and abs(cue.end-original.end)<.005: continue
            start=format_time(cue.start);end=format_time(cue.end)
            if parse_time(end)<=parse_time(start): continue
            values=list(event.fields)
            values[event.start_index]=_preserve_space(values[event.start_index],start)
            values[event.end_index]=_preserve_space(values[event.end_index],end)
            lines[event.line_index]=event.prefix+','.join(values)+event.line_ending
        return ''.join(lines)


def _protected(style: str, effect: str, text: str) -> bool:
    if _STYLE_SKIP.search(style.strip()) or effect.strip() or _TIMED_EFFECT.search(text): return True
    plain=re.sub(r'\{[^}]*\}', '',text).strip()
    if plain.startswith(('♪','♫')):return True
    if not plain:return True
    return False


def loads(content: str) -> ASSDocument:
    # Keep exact newline sequences and every non-event section, including font attachments.
    lines=content.splitlines(keepends=True)
    if not lines: raise ValueError('ASS subtitle file is empty.')
    section='';fields=None;all_events=[];protected=0;dialogue_count=0
    for i,line in enumerate(lines):
        body=line.rstrip('\r\n');ending=line[len(body):]
        sec=_SECTION.fullmatch(body.lstrip('\ufeff'))
        if sec:
            section=sec[1].strip().lower();fields=None;continue
        if section!='events':continue
        f=_FORMAT.fullmatch(body)
        if f:
            fields=[name.strip().lower() for name in f[1].split(',')]
            continue
        match=_EVENT.fullmatch(body)
        if not match:continue
        dialogue_count+=1
        if fields is None or not {'start','end','text'} <= set(fields) or fields[-1]!='text':
            raise ValueError('ASS Events must declare a valid Format line with Start, End and Text (Text last).')
        values=match[2].split(',',len(fields)-1)
        if len(values)!=len(fields):raise ValueError(f'Malformed ASS dialogue on line {i+1}.')
        start_index=fields.index('start');end_index=fields.index('end');text=values[fields.index('text')]
        style=values[fields.index('style')] if 'style' in fields else ''
        effect=values[fields.index('effect')] if 'effect' in fields else ''
        start=parse_time(values[start_index]);end=parse_time(values[end_index])
        if end<=start or _protected(style,effect,text):
            protected+=1;continue
        cue=Cue(str(i+1),start,end,text)
        all_events.append(Event(i,match[1],tuple(values),start_index,end_index,ending,cue))
    if not dialogue_count:raise ValueError('No Dialogue events were found in the ASS subtitle file.')
    # Exact simultaneous starts can represent Layered copies or two speakers: don't split them.
    occurrences=Counter(round(event.cue.start,2) for event in all_events)
    events=tuple(sorted((e for e in all_events if occurrences[round(e.cue.start,2)]==1),key=lambda e:(e.cue.start,e.line_index)))
    protected+=len(all_events)-len(events)
    if not events:raise ValueError('No eligible spoken dialogue found. This ASS file may contain only signs, karaoke or layered effects.')
    return ASSDocument(tuple(lines),events,protected)
