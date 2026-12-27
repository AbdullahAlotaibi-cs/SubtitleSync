import tempfile
import unittest
from pathlib import Path
from subtitle_sync.workflow import classify_files, export_new_subtitle
from subtitle_sync.srt import Cue, read

class WorkflowTests(unittest.TestCase):
    def test_drop_both(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);movie=p/'movie with spaces.MKV';subtitle=p/'Arabic subtitles.srt';other=p/'readme.txt'
            for f in (movie,subtitle,other):f.touch()
            m,s,ignored=classify_files([str(subtitle),str(movie),str(other)])
            self.assertEqual(m,str(movie.resolve()));self.assertEqual(s,str(subtitle.resolve()));self.assertEqual(ignored,[str(other)])
    def test_unsupported_and_missing_file(self):
        self.assertEqual(classify_files(['missing.srt']),(None,None,['missing.srt']))
    def test_export_never_overwrites(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);movie=p/'A movie.mkv';subtitle=p/'A movie.synced.srt'
            movie.touch();subtitle.write_text('original file')
            cues=[Cue('1',1,3,'مرحبا')]
            first=export_new_subtitle(str(movie),str(subtitle),cues)
            second=export_new_subtitle(str(movie),str(subtitle),cues)
            self.assertEqual(first.name,'A movie.synced-2.srt');self.assertEqual(second.name,'A movie.synced-3.srt')
            self.assertEqual(subtitle.read_text(),'original file');self.assertEqual(read(first)[0],cues)

if __name__=='__main__':unittest.main()
