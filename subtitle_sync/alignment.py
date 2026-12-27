from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass
import math
import re
from .srt import Cue

@dataclass(frozen=True)
class Word:
    start: float
    end: float
    probability: float = 1.0
    segment_start: bool = False

@dataclass(frozen=True)
class Anchor:
    start: float
    strength: float
    probability: float

@dataclass(frozen=True)
class Options:
    max_delay: float = 3.0
    max_advance: float = 1.25
    onset_gap: float = 0.18
    min_probability: float = 0.45
    start_buffer: float = 0.08
    min_duration: float = 0.65
    offset: float = 0.0
    min_change: float = 0.10

@dataclass(frozen=True)
class Result:
    original: Cue
    corrected: Cue
    status: str
    confidence: str
    anchor: float | None = None

    @property
    def shift(self) -> float:
        return self.corrected.start - self.original.start

    @property
    def changed(self) -> bool:
        return abs(self.shift) >= 0.001 or abs(self.corrected.end-self.original.end) >= 0.001


def speech_anchors(words: list[Word], options: Options) -> list[Anchor]:
    anchors: list[Anchor] = []
    previous_end = -math.inf
    for word in sorted(words, key=lambda w: (w.start,w.end)):
        if not (math.isfinite(word.start) and math.isfinite(word.end)) or word.end <= word.start: continue
        gap = max(0.0, word.start - previous_end)
        if word.probability >= options.min_probability:
            if gap >= options.onset_gap:
                strength = 1.0
            elif word.segment_start:
                strength = 0.76
            else:
                # Adjacent words help with tightly spaced dialogue, but only near a cue.
                strength = 0.26
            anchor = Anchor(max(0.0, word.start), strength, word.probability)
            if not anchors or anchor.start - anchors[-1].start > .025:
                anchors.append(anchor)
        previous_end = max(previous_end, word.end)
    return anchors


def _non_dialogue(text: str) -> bool:
    plain = re.sub(r'<[^>]+>|\{[^}]+\}', '', text).strip()
    if not plain: return True
    if plain.startswith(('♪', '♫')): return True
    # Whole-cue square/round bracket descriptions often represent sounds, not speech.
    lines = [x.strip() for x in plain.splitlines() if x.strip()]
    return all(re.fullmatch(r'\[[^\]]+\]|\([^()]+\)', x) for x in lines)


def align(cues: list[Cue], words: list[Word], options: Options = Options(), video_duration: float | None = None) -> list[Result]:
    if options.max_delay < 0 or options.max_advance < 0: raise ValueError('Timing search limits must be nonnegative.')
    anchors = speech_anchors(words, options)
    starts = [a.start for a in anchors]
    results: list[Result] = []
    last_anchor = -math.inf
    for i, original in enumerate(cues):
        expected = max(0.0, original.start + options.offset)
        next_expected = cues[i+1].start + options.offset if i+1 < len(cues) else math.inf
        baseline_end = max(expected+.001, original.end + options.offset)
        baseline = original.retimed(expected, baseline_end)
        if video_duration is not None and (expected >= video_duration or baseline_end > video_duration):
            results.append(Result(original, original, 'Outside video — kept', 'None'))
            continue
        if _non_dialogue(original.text):
            results.append(Result(original, baseline, 'Non-dialogue — offset only' if options.offset else 'Non-dialogue — kept', 'None'))
            continue
        # Do not match past the next cue, past the allowed window, or to a reused speech anchor.
        lo = max(0.0, expected - options.max_advance, last_anchor + 0.04)
        hi = min(expected + options.max_delay, next_expected - 0.05)
        if video_duration is not None: hi = min(hi, video_duration - .1)
        candidates = anchors[bisect_left(starts, lo):bisect_right(starts, hi)]
        scored: list[tuple[float, Anchor]] = []
        for anchor in candidates:
            delta = anchor.start - expected
            # Avoid guessing a dialogue line from a weak interior word far from the existing cue.
            if anchor.strength < .5 and abs(delta) > .32: continue
            # Prefer genuine speech onset over an arbitrary word, especially for forward delays.
            # Advancing is slightly penalized so uncertain matches do not reveal text early.
            score = abs(delta) * .62 + (1-anchor.strength) * 1.40 + (1-anchor.probability)*.65
            if delta < 0: score += .22 + abs(delta)*.12
            if abs(delta) > 1.5: score += .3
            scored.append((score, anchor))
        if not scored:
            results.append(Result(original, baseline, 'No nearby dialogue — offset only' if options.offset else 'No nearby dialogue — kept', 'None'))
            continue
        _, best = min(scored, key=lambda item: item[0])
        target = max(0.0, best.start + options.start_buffer)
        # Never shorten a cue to nothing or collide with its next original/offset cue.
        target = min(target, next_expected - .08)
        if video_duration is not None: target = min(target, video_duration-.1)
        if target < 0 or target >= next_expected or target < last_anchor:
            results.append(Result(original, baseline, 'Conflict — kept', 'None'))
            continue
        # Move the start toward dialogue; keep the original end unless there is too
        # little reading time. Later carry over the minimum necessary duration.
        end = max(baseline_end, target + min(options.min_duration, original.duration))
        end = min(end, next_expected - .04)
        if video_duration is not None: end = min(end, video_duration)
        if end <= target + .1:
            results.append(Result(original, baseline, 'Too little reading time — kept', 'None'))
            continue
        # A very tiny change is unnecessary and may just reflect timestamp noise.
        if abs(target - expected) < options.min_change:
            corrected = baseline
            status = 'Already close'
        else:
            corrected = original.retimed(round(target, 3), round(end, 3))
            status = 'Delayed' if corrected.start > original.start else 'Advanced'
        last_anchor = best.start
        confidence = 'High' if best.strength >= .95 and best.probability >= .7 and abs(best.start-expected) <= 1.5 else 'Review'
        results.append(Result(original, corrected, status, confidence, best.start))
    # The previous end can overlap a following cue shifted earlier. Trim only changed
    # preceding cues; if impossible, revert that preceding correction conservatively.
    for i in range(len(results)-1):
        current, nxt = results[i], results[i+1]
        if current.changed and current.corrected.end > nxt.corrected.start and current.original.end <= nxt.original.start:
            limit = nxt.corrected.start-.04
            if limit > current.corrected.start+.1:
                new = current.corrected.retimed(current.corrected.start, round(limit,3))
                results[i] = Result(current.original, new, current.status, 'Review', current.anchor)
            else:
                results[i] = Result(current.original, current.original, 'Conflict — kept', 'None')
    return results


@dataclass(frozen=True)
class SafePreview:
    cues: list[Cue]
    adjusted: frozenset[int]


def resolve_timing(results: list[Result], reverted: set[int] | None=None,
                   manual: set[int] | None=None, precision: int=3) -> SafePreview:
    """Keep the original timeline's order and avoid newly introduced adjacent overlaps.

    Resolve differences from the original, not from the last exported file.
    Prefer trimming an automatic cue's tail or retaining original timing; explicit
    manual edits take priority where possible. Only affected neighboring cues are
    revisited. A fallback restores an original timestamp, so the process terminates.
    """
    from collections import deque
    reverted = reverted or set()
    manual = manual or set()
    originals = [r.original for r in results]
    proposed = [r.original if i in reverted else r.corrected for i,r in enumerate(results)]
    def quantize(c):
        # Quantize before checking neighbors, especially for ASS's 0.01 s ticks.
        scale=10**precision
        return c.retimed(int(max(0,c.start)*scale+.5)/scale,int(max(0,c.end)*scale+.5)/scale)
    cues=[]
    for i,c in enumerate(proposed):
        q=quantize(c) if math.isfinite(c.start) and math.isfinite(c.end) else originals[i]
        cues.append(q if math.isfinite(q.start) and math.isfinite(q.end) and q.end>q.start else originals[i])
    # Original input defines what overlaps/order are already present.
    queue=deque(range(max(0,len(cues)-1))); pending=set(queue)
    def revisit(i):
        for j in (i-1,i):
            if 0<=j<len(cues)-1 and j not in pending:
                queue.append(j);pending.add(j)
    def restore(i):
        if cues[i]!=originals[i]:
            cues[i]=originals[i];revisit(i)
    while queue:
        i=queue.popleft();pending.remove(i);j=i+1
        a,b=cues[i],cues[j];oa,ob=originals[i],originals[j]
        inverted=(a.start>b.start+1e-8 and oa.start<=ob.start+1e-8) or (oa.start<ob.start-1e-8 and a.start>=b.start-1e-8)
        overlaps=oa.end<=ob.start+1e-8 and a.end>b.start+1e-8
        if not inverted and not overlaps:continue
        # Shorten a changed automatic cue if it still has usable reading time.
        if not inverted and overlaps and i not in reverted and i not in manual and a!=oa:
            limit=round(b.start,precision)
            if limit>=a.start+min(.12,oa.duration)-1e-8:
                cues[i]=a.retimed(a.start,limit);revisit(i);continue
        candidates=[k for k in (i,j) if cues[k]!=originals[k]]
        if not candidates:continue
        # Prefer restoring auto timing before overriding a user's direct drag.
        # A restored timestamp can affect the other neighbor, hence the queue.
        restore(min(candidates,key=lambda k:(k in manual, k in reverted, k)))
    adjusted=frozenset(i for i,(a,b) in enumerate(zip(cues,proposed))
                       if abs(a.start-b.start)>10**(-precision)/2+1e-8 or abs(a.end-b.end)>10**(-precision)/2+1e-8)
    return SafePreview(cues,adjusted)


def export_cues(results: list[Result], reverted: set[int] | None = None) -> list[Cue]:
    return resolve_timing(results,reverted).cues


def align_speech_spans(cues: list[Cue], spans: list[Word], options: Options = Options(), video_duration: float | None=None) -> list[Result]:
    """Conservative language-independent alignment using voice intervals, not word boundaries.

    A cue already inside a continuous speech interval is normally left alone. Only
    move it earlier to the start if that onset is nearby and the previous cue did
    not cover it. For a cue in silence, seek the first upcoming unclaimed onset.
    """
    if options.max_delay<0 or options.max_advance<0:raise ValueError('Timing search limits must be nonnegative.')
    valid=[]
    for span in sorted(spans,key=lambda w:(w.start,w.end)):
        if not(math.isfinite(span.start) and math.isfinite(span.end)) or span.end<=span.start:continue
        if valid and span.start<=valid[-1].end:
            previous=valid[-1];valid[-1]=Word(previous.start,max(previous.end,span.end),1,True)
        else:valid.append(Word(max(0,span.start),span.end,1,True))
    starts=[w.start for w in valid];used=set();results=[]
    for i,original in enumerate(cues):
        expected=max(0,original.start+options.offset)
        original_end=max(expected+.001,original.end+options.offset)
        next_expected=cues[i+1].start+options.offset if i+1<len(cues) else math.inf
        prev_end=cues[i-1].end+options.offset if i else -math.inf
        baseline=original.retimed(expected,original_end)
        if video_duration is not None and (expected>=video_duration or original_end>video_duration):
            results.append(Result(original,original,'Outside video — kept','None'));continue
        if _non_dialogue(original.text):
            results.append(Result(original,baseline,'Non-dialogue — kept','None'));continue
        previous_idx=bisect_right(starts,expected)-1
        active=previous_idx>=0 and valid[previous_idx].start<=expected<valid[previous_idx].end
        if active:
            span=valid[previous_idx]
            # If prior subtitle covered the onset, this is likely a later line
            # in the same continuous speech, not the beginning of a new line.
            can_advance=(previous_idx not in used and expected-span.start<=options.max_advance and prev_end<=span.start+.04)
            used.add(previous_idx)
            if not can_advance:
                results.append(Result(original,baseline,'Already in speech — kept','None'));continue
            selected=previous_idx
        else:
            selected=bisect_left(starts,expected)
            while selected<len(valid) and selected in used:selected+=1
            if selected>=len(valid) or valid[selected].start>expected+options.max_delay or valid[selected].start>=next_expected-.05:
                results.append(Result(original,baseline,'No nearby speech — kept','None'));continue
            # Don't move a cue into a much later utterance after its original end.
            if valid[selected].start>original_end+.2:
                results.append(Result(original,baseline,'Speech after cue — review original','None'));continue
        onset=valid[selected].start;target=max(0,onset+options.start_buffer)
        if abs(target-expected)<options.min_change:
            used.add(selected);results.append(Result(original,baseline,'Already close','None',onset));continue
        if target>=next_expected-.10:
            results.append(Result(original,baseline,'Conflict — kept','None'));continue
        end=max(original_end,target+min(options.min_duration,original.duration))
        end=min(end,next_expected-.04)
        if video_duration is not None:end=min(end,video_duration)
        if end<=target+.1:
            results.append(Result(original,baseline,'Too little reading time — kept','None'));continue
        # Don't shorten an earlier cue solely because a later cue advanced.
        if results and results[-1].corrected.end>target and original.start>=results[-1].original.end and target<expected:
            results.append(Result(original,baseline,'Previous cue conflict — kept','None'));continue
        used.add(selected)
        corrected=original.retimed(round(target,3),round(end,3))
        status='Delayed to speech' if corrected.start>expected else 'Advanced to speech'
        results.append(Result(original,corrected,status,'Review',onset))
    return results
