import unittest
from subtitle_sync.alignment import Word, Options, align, export_cues
from subtitle_sync.srt import Cue, loads, dumps, format_time

class TimingTests(unittest.TestCase):
    def test_delays_early_subtitle(self):
        cues=[Cue('1',10,13,'مرحبا')]
        results=align(cues,[Word(11.2,11.5,.99,True),Word(11.6,12.0,.95)],Options())
        self.assertAlmostEqual(results[0].corrected.start,11.28)
        self.assertEqual(results[0].original.text,results[0].corrected.text)
        self.assertEqual(results[0].confidence,'High')
    def test_advances_late_subtitle(self):
        r=align([Cue('1',10,13,'Hello')],[Word(9,9.2,.99,True)],Options())[0]
        self.assertAlmostEqual(r.corrected.start,9.08)
    def test_never_advances_when_disabled(self):
        r=align([Cue('1',10,13,'Hi')],[Word(9,9.2,.99,True)],Options(max_advance=0))[0]
        self.assertFalse(r.changed)
    def test_no_speech_unchanged(self):
        c=Cue('2',4,6,'Keep me')
        self.assertEqual(align([c],[Word(50,51)])[0].corrected,c)
    def test_non_dialogue_unchanged(self):
        c=Cue('1',5,8,'[door closes]')
        self.assertFalse(align([c],[Word(6,7)])[0].changed)
    def test_next_cue_not_stolen(self):
        cues=[Cue('1',10,11,'one'),Cue('2',12,14,'two')]
        r=align(cues,[Word(12.1,12.6,.99,True)])
        self.assertFalse(r[0].changed)
        self.assertEqual(r[1].corrected.start,12.18)
    def test_short_reading_time_capped_by_next(self):
        cues=[Cue('1',10,10.9,'one'),Cue('2',11,14,'two')]
        r=align(cues,[Word(10.7,10.9,.99,True),Word(11.2,11.4,.99,True)])
        out=export_cues(r)
        self.assertLessEqual(out[0].end,out[1].start)
    def test_manual_offset(self):
        r=align([Cue('1',4,6,'Hello')],[],Options(offset=5))[0]
        self.assertEqual(r.corrected.start,9)
        self.assertEqual(r.corrected.end,11)
    def test_revert(self):
        c=Cue('1',10,13,'Hi'); r=align([c],[Word(11,11.4,.99,True)])
        self.assertEqual(export_cues(r,{0}),[c])
    def test_no_reused_anchor(self):
        cues=[Cue('1',10,10.5,'one'),Cue('2',10.9,12,'two')]
        r=align(cues,[Word(10.6,10.8,.99,True)])
        self.assertTrue(r[0].changed)
        self.assertFalse(r[1].changed)
    def test_preserves_arabic_and_multiline(self):
        text='1\n00:00:10,000 --> 00:00:13,000\nمرحبا\n<i>كيف حالك؟</i>\n\n2\n00:00:15,000 --> 00:00:16,000\nHello!\n'
        c=loads(text);self.assertEqual(loads(dumps(c)),c)
    def test_format_rounding(self):
        self.assertEqual(format_time(59.9999),'00:01:00,000')

if __name__=='__main__': unittest.main()
