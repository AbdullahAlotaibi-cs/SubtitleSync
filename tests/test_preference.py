import unittest
from subtitle_sync.preference import snap_offset,description,pixel_for_time,time_for_pixel,offset_for_drag,MIN_OFFSET,MAX_OFFSET
from subtitle_sync.alignment import align,align_speech_spans,Options,Word
from subtitle_sync.srt import Cue

class PreferenceTests(unittest.TestCase):
    def test_default_at_speech(self):self.assertEqual(description(0),'At the same time as speech')
    def test_snap_and_bounds(self):
        self.assertEqual(snap_offset(.173),.15)
        self.assertEqual(snap_offset(-.173),-.15)
        self.assertEqual(snap_offset(99),MAX_OFFSET)
        self.assertEqual(snap_offset(-99),MIN_OFFSET)
    def test_descriptions(self):
        self.assertEqual(description(-.4),'0.40 s before speech')
        self.assertEqual(description(.4),'0.40 s after speech')
    def test_position_round_trip(self):
        for t in (-2,0,1.2,2):self.assertAlmostEqual(time_for_pixel(pixel_for_time(t,100,750),100,750),t)
    def test_drag_moves_global_preference(self):
        self.assertEqual(offset_for_drag(0,50,100,750),.5)
        self.assertEqual(offset_for_drag(.5,-100,100,750),-.5)
    def test_before_after_and_at_applied_to_both_engines(self):
        cues=[Cue('1',9,13,'Test')];speech=[Word(10,12,0.99,True)]
        for engine in (align,align_speech_spans):
            for offset in (-.4,0,.3):
                with self.subTest(engine=engine.__name__,offset=offset):
                    r=engine(cues,speech,Options(start_buffer=offset,min_change=.01))[0]
                    self.assertAlmostEqual(r.corrected.start,10+offset)
    def test_small_chosen_offset_is_not_ignored(self):
        cues=[Cue('1',10,13,'Test')];speech=[Word(10,12,0.99,True)]
        for engine in (align,align_speech_spans):
            with self.subTest(engine=engine.__name__):
                r=engine(cues,speech,Options(start_buffer=.05,min_change=.01))[0]
                self.assertAlmostEqual(r.corrected.start,10.05)
    def test_negative_preference_never_creates_negative_time(self):
        cue=Cue('1',.1,2,'Test');speech=[Word(.25,1.5,.99,True)]
        for engine in (align,align_speech_spans):
            r=engine([cue],speech,Options(start_buffer=-2,min_change=.01))[0]
            self.assertGreaterEqual(r.corrected.start,0)

if __name__=='__main__':unittest.main()
