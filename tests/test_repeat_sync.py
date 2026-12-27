import hashlib
import random
import tempfile
import unittest
from pathlib import Path
from subtitle_sync.alignment import Options, Result, Word, align, align_speech_spans, resolve_timing
from subtitle_sync.srt import Cue
from subtitle_sync import subtitles
from subtitle_sync.workflow import export_new_subtitle, update_exported_subtitle
from subtitle_sync.design import layout_size

def result(cue,start,end):
    return Result(cue,cue.retimed(start,end),'test','Review')

class RepeatSyncTests(unittest.TestCase):
    def assert_safe(self, originals,preview):
        self.assertEqual([c.index for c in originals],[c.index for c in preview])
        self.assertEqual([c.text for c in originals],[c.text for c in preview])
        self.assertTrue(all(c.start>=0 and c.end>c.start for c in preview))
        for a,b,oa,ob in zip(preview,preview[1:],originals,originals[1:]):
            self.assertLessEqual(a.start,b.start+1e-8)
            if oa.end<=ob.start:self.assertLessEqual(a.end,b.start+1e-8)
    def test_inversion_from_early_offset_resolved_not_blocked(self):
        cues=[Cue('1',10,12,'one'),Cue('2',12,13,'two'),Cue('3',13,15,'three')]
        r=[result(cues[0],11.9,12.0),result(cues[1],10.9,11.5),result(cues[2],13.2,15)]
        out=resolve_timing(r,precision=2)
        self.assert_safe(cues,out.cues);self.assertTrue(out.adjusted);self.assertEqual(out.cues[2].start,13.2)
    def test_reverted_cue_safe(self):
        a,b=Cue('1',10,11,'one'),Cue('2',11,12,'two')
        out=resolve_timing([result(a,10.75,11.4),result(b,11.5,12.2)],{1},precision=2)
        self.assert_safe([a,b],out.cues);self.assertEqual(out.cues[1],b)
    def test_manual_priority(self):
        a,b=Cue('1',10,11,'one'),Cue('2',11,12,'two')
        out=resolve_timing([result(a,10.1,10.3),result(b,10.25,11.9)],manual={1})
        self.assert_safe([a,b],out.cues);self.assertEqual(out.cues[1].start,10.25)
    def test_dense_repeated_preferences_both_modes(self):
        rng=random.Random(2345)
        originals=[]
        time=0
        for i in range(328):
            start=round(time,2);end=round(start+rng.uniform(.2,1.5),2)
            originals.append(Cue(str(i),start,end,f'cue {i}'));time=end+rng.uniform(0,.3)
        spans=[Word(c.start+.12,c.end-.02) for c in originals if c.duration>.2]
        for engine in (align,align_speech_spans):
            first=None
            for offset in (0,-.45,.5,-2,2,-.45,0):
                r=engine(originals,spans,Options(start_buffer=offset,min_change=.01))
                out=resolve_timing(r,precision=2).cues
                self.assert_safe(originals,out)
                if first is None:first=out
            self.assertEqual(first,out)
    def test_original_overlaps_allowed(self):
        a,b=Cue('1',1,3,'one'),Cue('2',2,4,'two')
        out=resolve_timing([result(a,1,3),result(b,2,4)]).cues
        self.assertEqual(out,[a,b])
    def test_multiple_exports_update_same_file_and_leave_source(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);video=p/'movie.mp4';video.touch()
            source=p/'source.ass';raw=b'[Events]\nFormat: Start, End, Text\nDialogue: 0:00:10.00,0:00:13.00,test\n';source.write_bytes(raw)
            doc=subtitles.read(source);cue=doc.cues[0]
            out=export_new_subtitle(str(video),str(source),[cue.retimed(11,13)],doc)
            for start in (10.55,11.5,10.3,11):
                digest=hashlib.sha256(out.read_bytes()).hexdigest()
                self.assertTrue(update_exported_subtitle(str(source),out,doc,[cue.retimed(start,13)],digest))
                self.assertAlmostEqual(subtitles.read(out).cues[0].start,start)
                self.assertEqual(source.read_bytes(),raw)
            self.assertEqual(list(p.glob('*.synced*.ass')),[out])
            digest=hashlib.sha256(out.read_bytes()).hexdigest()
            out.write_bytes(b'changed externally')
            self.assertFalse(update_exported_subtitle(str(source),out,doc,[cue],digest))
            self.assertEqual(out.read_bytes(),b'changed externally')
            self.assertFalse(update_exported_subtitle(str(source),source,doc,[cue],hashlib.sha256(raw).hexdigest()))
    def test_layout_fits_smaller_display_and_fixed_width(self):
        self.assertEqual(layout_size(1920,1080,700),(1120,700))
        self.assertEqual(layout_size(1920,1080,1030),(1120,984))
        self.assertEqual(layout_size(1280,720,1000),(1120,624))
if __name__=='__main__':unittest.main()
