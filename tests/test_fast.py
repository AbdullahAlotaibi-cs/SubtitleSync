import sys
import threading
import types
import unittest
from unittest.mock import patch
from subtitle_sync.alignment import Word,Options,align_speech_spans,export_cues
from subtitle_sync.recognition import analyze_speech_starts,Cancelled
from subtitle_sync.srt import Cue

class FastTests(unittest.TestCase):
    def test_early_cue_delays_to_start_without_transcription(self):
        cue=Cue('1',10,13,'Hello')
        r=align_speech_spans([cue],[Word(11.2,12.4)])[0]
        self.assertAlmostEqual(r.corrected.start,11.28)
        self.assertEqual(r.corrected.end,13)
        self.assertEqual(r.corrected.text,'Hello')
        self.assertEqual(r.confidence,'Review')
    def test_late_cue_advances_to_unclaimed_onset(self):
        r=align_speech_spans([Cue('1',10,13,'Hello')],[Word(9.4,12)])[0]
        self.assertAlmostEqual(r.corrected.start,9.48)
    def test_does_not_advance_into_previous_subtitle(self):
        cues=[Cue('1',9,10,'First'),Cue('2',10,12,'Second')]
        results=align_speech_spans(cues,[Word(9.1,11.8)])
        self.assertEqual(results[1].corrected,cues[1])
    def test_continuous_speech_is_not_reused(self):
        cues=[Cue('1',9,10,'First'),Cue('2',10.1,12,'Second')]
        results=align_speech_spans(cues,[Word(9.3,11.8)])
        self.assertTrue(results[0].changed)
        self.assertEqual(results[1].corrected,cues[1])
        self.assertEqual(len(export_cues(results)),2)
    def test_does_not_steal_next_cue(self):
        cues=[Cue('1',9,10,'First'),Cue('2',10.5,12,'Second')]
        results=align_speech_spans(cues,[Word(10.7,11.8)])
        self.assertEqual(results[0].corrected,cues[0])
        self.assertTrue(results[1].changed)
    def test_no_nearby_speech_is_kept(self):
        cue=Cue('1',5,6,'Hi')
        self.assertEqual(align_speech_spans([cue],[Word(30,32)])[0].corrected,cue)
    def test_advance_disabled(self):
        cue=Cue('1',10,12,'Hi')
        self.assertEqual(align_speech_spans([cue],[Word(9.5,11)],Options(max_advance=0))[0].corrected,cue)
    def test_speech_after_original_cue_kept(self):
        cue=Cue('1',10,11,'Hi')
        self.assertEqual(align_speech_spans([cue],[Word(12,13)])[0].corrected,cue)
    def test_non_dialogue_kept(self):
        cue=Cue('1',10,12,'[door closes]')
        self.assertEqual(align_speech_spans([cue],[Word(11,12)])[0].corrected,cue)
    def test_fast_backend_only_calls_vad_and_converts_samples(self):
        pkg=types.ModuleType('faster_whisper');pkg.__path__=[]
        audio=types.ModuleType('faster_whisper.audio'); vad=types.ModuleType('faster_whisper.vad')
        audio.decode_audio=lambda path,sampling_rate:range(16000*4)
        vad.VadOptions=lambda **kwargs:kwargs
        def fake_vad(samples,opts):
            self.assertEqual(opts['speech_pad_ms'],0)
            return [{'start':16000,'end':32000}]
        vad.get_speech_timestamps=fake_vad
        with patch.dict(sys.modules,{'faster_whisper':pkg,'faster_whisper.audio':audio,'faster_whisper.vad':vad}):
            spans,duration,mode=analyze_speech_starts('test.mp4',threading.Event(),lambda *_:None)
        self.assertEqual(duration,4)
        self.assertEqual(spans,[Word(1,2,1,True)])
    def test_tk_options_not_overridden(self):
        import tkinter as tk
        from subtitle_sync.gui import SubtitleSyncApp
        self.assertIs(SubtitleSyncApp._options,tk.Misc._options)
        self.assertTrue(callable(SubtitleSyncApp._alignment_options))

if __name__=='__main__':unittest.main()
