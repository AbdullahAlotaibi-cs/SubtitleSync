from __future__ import annotations
from dataclasses import dataclass
from math import ceil, floor, isfinite
from .srt import Cue
from .alignment import Word

@dataclass(frozen=True)
class TimeRange:
    start: float
    end: float

    @property
    def duration(self)->float:return self.end-self.start

    def x(self,t:float, left:float, right:float)->float:
        return left+(t-self.start)/max(.001,self.duration)*(right-left)

    def time(self,x:float,left:float,right:float)->float:
        return self.start+(x-left)/max(1,right-left)*self.duration

@dataclass(frozen=True)
class DragLimits:
    earliest: float
    latest_end: float
    latest_start: float
    min_duration: float=.12


def window(original:Cue,corrected:Cue,max_advance:float,max_delay:float,video_duration:float|None=None)->TimeRange:
    lo=max(0,min(original.start,corrected.start)-max(1.0,min(max_advance,.90)+.6))
    hi=max(original.end,corrected.end,original.start+min(max_delay,3.0)) + 1.0
    if video_duration is not None:hi=min(video_duration,hi)
    if hi-lo<2.5:
        hi=lo+2.5
        if video_duration and hi>video_duration:
            hi=video_duration;lo=max(0,hi-2.5)
    return TimeRange(lo,max(lo+.12,hi))


def tick_values(span:TimeRange,width:float)->list[float]:
    desired=span.duration/max(2,width/95)
    step=next((x for x in (.1,.2,.25,.5,1,2,5,10,15,30,60,120,300,600) if x>=desired),max(600,ceil(desired/600)*600))
    first=ceil(span.start/step-1e-9)*step
    return [round(first+i*step,3) for i in range(max(0,int(floor((span.end-first)/step+1e-9))+1))]


def format_label(seconds:float)->str:
    tenths=max(0,int(seconds*10+.5));m,r=divmod(tenths,600);s,d=divmod(r,10)
    return f'{m:02d}:{s:02d}.{d}'


def visible_spans(spans:list[Word],span:TimeRange)->list[tuple[float,float]]:
    output=[]
    for speech in spans:
        if speech.end<=span.start or speech.start>=span.end:continue
        start=max(span.start,speech.start);end=min(span.end,speech.end)
        if end>start:output.append((start,end))
    return output


def limits_for(cues:list[Cue],originals:list[Cue],idx:int,video_duration:float|None)->DragLimits:
    current=cues[idx];original=originals[idx]
    # Avoid introducing overlaps where the original did not overlap. Existing
    # layered/overlapping dialogue retains freedom, while start order is preserved.
    earliest=0.0;latest_end=video_duration if video_duration and isfinite(video_duration) else max(current.end,original.end)+3600
    latest_start=latest_end-.12
    if idx:
        prev,prev_orig=cues[idx-1],originals[idx-1]
        earliest=max(0.0,prev.end+.01 if prev_orig.end<=original.start else prev.start)
    if idx+1<len(cues):
        nxt,nxt_orig=cues[idx+1],originals[idx+1]
        latest_start=min(latest_start,nxt.start-.01)
        if original.end<=nxt_orig.start:latest_end=min(latest_end,nxt.start-.01)
    # Keep an already-valid original/automatic proposal usable even if there is
    # an unusual overlap or very short original cue.
    earliest=min(earliest,current.start);latest_end=max(latest_end,current.end);latest_start=max(latest_start,current.start)
    return DragLimits(earliest,latest_end,latest_start,min(.12,max(.01,current.duration)))


def drag_interval(cue:Cue,delta:float,part:str,limits:DragLimits)->Cue:
    """Drag an edge or the whole interval, returning safe quantized timestamps."""
    if not isfinite(delta):return cue
    lim=limits;minimum=lim.min_duration
    if part=='start':
        lo=lim.earliest;hi=max(lo,min(cue.end-minimum,lim.latest_start));start=min(hi,max(lo,cue.start+delta));end=cue.end
    elif part=='end':
        start=cue.start;lo=start+minimum;hi=max(lo,lim.latest_end);end=min(hi,max(lo,cue.end+delta))
    elif part=='body':
        lo=lim.earliest;hi=max(lo,min(lim.latest_start,lim.latest_end-cue.duration))
        start=min(hi,max(lo,cue.start+delta));end=start+cue.duration
    else:raise ValueError('Unknown timeline drag action.')
    return cue.retimed(round(start,3),round(end,3))
