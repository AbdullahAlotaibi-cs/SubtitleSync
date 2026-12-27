import tempfile
import unittest
from pathlib import Path
from subtitle_sync import ass,subtitles
from subtitle_sync.alignment import Word,align,export_cues
from subtitle_sync.workflow import classify_files,export_new_subtitle

HEADER='[Script Info]\r\nTitle: Original test anime\r\n[V4+ Styles]\r\nFormat: Name, Fontname, Fontsize\r\nStyle: Default,Example Font,40\r\nStyle: Signs,Example Font,30\r\n[Events]\r\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\r\n'
DIALOGUE=r'Dialogue: 0,0:00:10.00,0:00:13.00,Default,Actor,0,0,0,,{\i1}مرحبا, كيف حالك؟\Nこんにちは{\i0}'+'\r\n'
SIGNS=r'Dialogue: 1,0:00:09.00,0:00:12.00,Signs,,0,0,0,,{\pos(200,80)}School'+'\r\n'
KARAOKE=r'Dialogue: 0,0:00:20.00,0:00:23.00,Default,,0,0,0,,{\k32}la{\k54}la'+'\r\n'
ANIMATION=r'Dialogue: 2,0:00:30.00,0:00:33.00,Default,,0,0,0,,{\move(1,2,3,4)}Notice'+'\r\n'
COMMENT='Comment: 0,0:00:05.00,0:00:06.00,Default,,0,0,0,,Editor note\r\n'
SAMPLE=HEADER+SIGNS+COMMENT+DIALOGUE+KARAOKE+ANIMATION

class ASSTests(unittest.TestCase):
    def test_exact_round_trip(self):
        doc=ass.loads(SAMPLE)
        self.assertEqual(len(doc.cues),1)
        self.assertEqual(doc.protected_count,3)
        self.assertEqual(doc.render(doc.cues),SAMPLE)
    def test_only_dialogue_timestamps_change(self):
        doc=ass.loads(SAMPLE)
        r=align(doc.cues,[Word(11.2,11.6,.99,True),Word(11.8,12.2,.95)])
        output=doc.render(export_cues(r))
        expected=SAMPLE.replace('0:00:10.00,0:00:13.00,Default,Actor','0:00:11.28,0:00:13.00,Default,Actor')
        self.assertEqual(output,expected)
        self.assertEqual(ass.loads(output).cues[0].text,doc.cues[0].text)
    def test_timestamp_rounding(self):
        self.assertEqual(ass.format_time(59.999),'0:01:00.00')
        self.assertEqual(ass.parse_time('1:00:00.10'),3600.1)
    def test_unsorted_events_keep_original_line_order(self):
        later=DIALOGUE.replace('0:00:10.00,0:00:13.00','0:00:40.00,0:00:43.00')
        doc=ass.loads(HEADER+later+DIALOGUE)
        self.assertEqual([cue.start for cue in doc.cues],[10,40])
        output=doc.render([doc.cues[0].retimed(10.5,13),doc.cues[1].retimed(40.5,43)])
        self.assertLess(output.index('0:00:40.50'),output.index('0:00:10.50'))
    def test_simultaneous_layered_dialogue_protected(self):
        other=DIALOGUE.replace('0:00:10.00,0:00:13.00','0:00:40.00,0:00:43.00')
        doc=ass.loads(HEADER+DIALOGUE+DIALOGUE+other)
        self.assertEqual(doc.protected_count,2)
        self.assertEqual(len(doc.cues),1)
        self.assertEqual(doc.render(doc.cues),HEADER+DIALOGUE+DIALOGUE+other)
    def test_ass_and_mp4_drop_and_same_extension_export(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);movie=p/'Anime episode.mp4';subtitle=p/'Anime episode.ASS';movie.touch();subtitle.write_bytes(SAMPLE.encode('utf-8-sig'))
            m,s,ignored=classify_files([str(movie),str(subtitle)])
            self.assertEqual((m,s,ignored),(str(movie.resolve()),str(subtitle.resolve()),[]))
            doc=subtitles.read(subtitle);changed=[doc.cues[0].retimed(11.2,13)]
            out=export_new_subtitle(m,s,changed,doc)
            self.assertEqual(out.name,'Anime episode.synced.ass')
            out2=export_new_subtitle(m,s,changed,doc)
            self.assertEqual(out2.name,'Anime episode.synced-2.ass')
            self.assertEqual(subtitle.read_bytes(),SAMPLE.encode('utf-8-sig'))
            self.assertEqual(subtitles.read(out).cues[0].start,11.2)
            self.assertIn(SIGNS.encode('utf-8'),out.read_bytes())
    def test_utf16_kept_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'episode.ass';raw=SAMPLE.encode('utf-16');p.write_bytes(raw)
            doc=subtitles.read(p)
            self.assertEqual(doc.to_bytes(doc.cues),raw)
    def test_wrong_extension_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'episode.ass';p.write_text(SAMPLE,encoding='utf-8')
            doc=subtitles.read(p)
            with self.assertRaises(ValueError):doc.write(p.with_suffix('.srt'),doc.cues)
    def test_alternative_format_order(self):
        content='[Events]\nFormat: End, Start, Style, Text\nDialogue: 0:00:03.00, 0:00:01.00 ,Default,Hi, there\n'
        doc=ass.loads(content);changed=[doc.cues[0].retimed(1.5,3)]
        self.assertEqual(doc.render(changed),'[Events]\nFormat: End, Start, Style, Text\nDialogue: 0:00:03.00, 0:00:01.50 ,Default,Hi, there\n')

if __name__=='__main__':unittest.main()
