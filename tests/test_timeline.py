import tempfile
import unittest
from pathlib import Path
from subtitle_sync.timeline import TimeRange,DragLimits,window,tick_values,visible_spans,format_label,limits_for,drag_interval
from subtitle_sync.srt import Cue
from subtitle_sync.alignment import Word
from setup_once import fingerprint,marker_matches

class TimelineTests(unittest.TestCase):
    def test_time_pixel_round_trip(self):
        span=TimeRange(10,20)
        self.assertAlmostEqual(span.time(span.x(15.3,120,900),120,900),15.3)
    def test_window_fits_both_intervals(self):
        original=Cue('1',10,12,'Hello');corrected=original.retimed(11.2,13.5)
        span=window(original,corrected,1.25,3,100)
        self.assertLessEqual(span.start,original.start);self.assertGreaterEqual(span.end,corrected.end)
    def test_timeline_clips_to_video_end(self):
        cue=Cue('1',98,99.5,'Hello')
        span=window(cue,cue,1.25,3,100)
        self.assertLessEqual(span.end,100)
        self.assertGreaterEqual(span.end,cue.end)
    def test_visible_speech_segments_clipped(self):
        self.assertEqual(visible_spans([Word(2,4),Word(7,9),Word(20,21)],TimeRange(3,8)),[(3,4),(7,8)])
    def test_ticks_are_within_range(self):
        span=TimeRange(10.13,22.4);ticks=tick_values(span,620)
        self.assertTrue(ticks);self.assertTrue(all(span.start<=t<=span.end for t in ticks));self.assertEqual(ticks,sorted(ticks))
    def test_drag_body_preserves_duration_and_text(self):
        cue=Cue('1',10,12,'مرحبا')
        result=drag_interval(cue,1.25,'body',DragLimits(0,20,18))
        self.assertEqual((result.start,result.end,result.text),(11.25,13.25,'مرحبا'))
    def test_left_handle_changes_only_start(self):
        cue=Cue('1',10,12,'Hi')
        result=drag_interval(cue,.8,'start',DragLimits(0,20,18))
        self.assertEqual((result.start,result.end),(10.8,12))
    def test_right_handle_changes_only_end(self):
        cue=Cue('1',10,12,'Hi')
        result=drag_interval(cue,-.75,'end',DragLimits(0,20,18))
        self.assertEqual((result.start,result.end),(10,11.25))
    def test_minimum_duration_and_bounds(self):
        cue=Cue('1',10,12,'Hi');lim=DragLimits(8,14,13)
        self.assertAlmostEqual(drag_interval(cue,50,'start',lim).duration,.12)
        self.assertAlmostEqual(drag_interval(cue,-50,'end',lim).duration,.12)
        self.assertEqual(drag_interval(cue,50,'body',lim).end,14)
        self.assertEqual(drag_interval(cue,-50,'body',lim).start,8)
    def test_neighbor_constraints(self):
        cues=[Cue('1',2,4,'First'),Cue('2',5,6,'Second'),Cue('3',7,9,'Third')]
        lim=limits_for(cues,cues,1,20)
        self.assertGreaterEqual(drag_interval(cues[1],-5,'body',lim).start,4)
        self.assertLess(drag_interval(cues[1],5,'body',lim).end,7)
    def test_setup_marker_changes_only_when_requirements_change(self):
        with tempfile.TemporaryDirectory() as d:
            import json
            root=Path(d);requirements=root/'requirements.txt';marker=root/'marker.json';requirements.write_text('av<19')
            digest=fingerprint(requirements);self.assertFalse(marker_matches(marker,digest));marker.write_text(json.dumps({'requirements':digest}));self.assertTrue(marker_matches(marker,digest));requirements.write_text('av<20');self.assertFalse(marker_matches(marker,fingerprint(requirements)))
    def test_format_clock(self):self.assertEqual(format_label(61.25),'01:01.3')

if __name__=='__main__':unittest.main()
