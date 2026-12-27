from __future__ import annotations
from collections.abc import Callable
from threading import Event
from .alignment import Word

class Cancelled(Exception): pass


def analyze_video(path: str, model_name: str, language: str | None, cancel: Event,
                  update: Callable[[str, float | None], None]) -> tuple[list[Word], float, str]:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError('Speech engine is not installed. Run setup.bat first.') from exc
    update(f'Loading {model_name} model (first use downloads model files)…', None)
    model = WhisperModel(model_name, device='cpu', compute_type='int8')
    if cancel.is_set(): raise Cancelled()
    update('Analyzing dialogue in the video…', None)
    segments, info = model.transcribe(path, language=language, task='transcribe',
        word_timestamps=True, vad_filter=True, beam_size=3,
        condition_on_previous_text=False,
        vad_parameters={'min_silence_duration_ms': 350})
    words: list[Word] = []
    total = float(info.duration or 0)
    for seg in segments:
        if cancel.is_set(): raise Cancelled()
        for i, word in enumerate(seg.words or []):
            if word.start is None or word.end is None: continue
            words.append(Word(float(word.start), float(word.end), float(word.probability or 0), i==0))
        update(f'Analyzing dialogue: {len(words):,} words', min(99.0, 100*seg.end/total) if total else None)
    if cancel.is_set(): raise Cancelled()
    if not words: raise RuntimeError('No speech timestamps found. Try another audio track, language, or speech model.')
    update('Speech analysis complete.', 100)
    return words, total, str(info.language)


def analyze_speech_starts(path: str, cancel: Event,
                          update: Callable[[str, float | None], None]) -> tuple[list[Word], float, str]:
    """Detect speech intervals with bundled Silero VAD; no Whisper transcription/model download."""
    try:
        from faster_whisper.audio import decode_audio
        from faster_whisper.vad import VadOptions, get_speech_timestamps
    except ImportError as exc:
        raise RuntimeError('Speech engine is not installed. Run setup.bat first.') from exc
    update('Fast mode: decoding the movie audio…',None)
    audio=decode_audio(path,sampling_rate=16000)
    if cancel.is_set(): raise Cancelled()
    total=len(audio)/16000
    if not total: raise RuntimeError('The video contains no decodable audio.')
    update('Fast mode: detecting speech starts (no transcription)…',None)
    # Short pauses separate anime dialogue; do not pad starts earlier than the speech detector.
    speech=get_speech_timestamps(audio,VadOptions(threshold=.5,min_speech_duration_ms=100,min_silence_duration_ms=150,speech_pad_ms=0))
    if cancel.is_set(): raise Cancelled()
    spans=[Word(float(s['start'])/16000,float(s['end'])/16000,1.0,True) for s in speech if s['end']>s['start']]
    if not spans: raise RuntimeError('No speech intervals were detected. Try Detailed mode or check the video audio.')
    update(f'Fast mode: detected {len(spans):,} speech intervals.',100)
    return spans,total,'Fast mode · speech onset detection'
