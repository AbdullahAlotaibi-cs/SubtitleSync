import unittest
from pathlib import Path
from subtitle_sync.dialogs import centered_position
from subtitle_sync.app_settings import AppSettings, MODES, validate_form, analysis_signature
from subtitle_sync.help_content import TOPICS,markdown

class DialogTests(unittest.TestCase):
    def test_center_relative_to_moved_parent_not_screen(self):
        screen=(0,0,2560,1400);size=(600,500)
        self.assertEqual(centered_position((60,100,1120,780),size,screen),(320,240))
        self.assertEqual(centered_position((1000,410,1120,780),size,screen),(1260,550))
    def test_negative_monitor_coordinates(self):
        self.assertEqual(centered_position((-1750,200,1120,780),(700,600),(-1920,0,1920,1040),margin=0),(-1540,290))
    def test_negative_vertical_screen(self):
        self.assertEqual(centered_position((400,-950,1000,600),(620,500),(0,-1080,1920,1040)),(590,-900))
    def test_clamp_near_work_area_edges(self):
        work=(0,0,1920,1040)
        self.assertEqual(centered_position((1600,850,1000,700),(700,650),work),(1212,382))
        self.assertEqual(centered_position((-500,-100,400,400),(700,650),work),(8,8))
    def test_owner_moves_when_popup_reopens(self):
        first=centered_position((70,100,800,500),(500,300),(0,0,1920,1040))
        second=centered_position((570,300,800,500),(500,300),(0,0,1920,1040))
        self.assertEqual((second[0]-first[0],second[1]-first[1]),(500,200))

class SettingsTests(unittest.TestCase):
    def values(self,**kw):
        return dict({'mode':MODES[0],'model':'base','language':'Auto detect','offset':'0','advance':'1.25','delay':'3'},**kw)
    def test_default_values(self):
        self.assertEqual(validate_form(self.values(),0),AppSettings())
    def test_keeps_appearance_and_detailed_options(self):
        p=validate_form(self.values(mode=MODES[1],model='small',language='Japanese',offset='-0.45',advance='2',delay='4'),.25)
        self.assertEqual((p.mode,p.model,p.language,p.global_offset,p.search_advance,p.search_delay,p.appearance),(MODES[1],'small','Japanese',-.45,2.,4.,.25))
    def test_invalid_numbers_rejected(self):
        for key,val in [('offset','abc'),('advance','nan'),('delay','inf'),('delay','16'),('advance','-1'),('offset','3601'),('offset','-3601')]:
            with self.subTest(key=key,value=val):
                with self.assertRaises(ValueError):validate_form(self.values(**{key:val}),0)
    def test_invalid_choices_rejected(self):
        for key,val in [('mode','unknown'),('model','huge'),('language','nonsense')]:
            with self.assertRaises(ValueError):validate_form(self.values(**{key:val}),0)
    def test_active_detection_settings(self):
        a=analysis_signature(self.values(model='small',language='Japanese'))
        self.assertEqual(a,analysis_signature(self.values(model='medium',language='English')))
        b=analysis_signature(self.values(mode=MODES[1],model='small',language='Japanese'))
        self.assertNotEqual(a,b)
        self.assertNotEqual(b,analysis_signature(self.values(mode=MODES[1],model='base',language='Japanese')))

class GuideTests(unittest.TestCase):
    def test_guide_matches_source(self):
        self.assertEqual(Path(__file__).resolve().parents[1].joinpath('USER_GUIDE.md').read_text(encoding='utf-8'),markdown())
    def test_topics_and_button_coverage(self):
        self.assertEqual(len(TOPICS),5)
        guide=markdown()
        for text in ('Analyze & sync','Browse / Change','Export subtitle','Update export','Match speech','Review cues','Find cue',
                     'Restore auto timing','Keep original timing','Previous / Next','Cancel','Open output folder',
                     'Max search advance','Max search delay','Manual offset','Audio language','Speech model','Apply','Reset defaults',
                     'Copy support info','Open local logs','Help / F1','About'):
            self.assertIn(text,guide)
        self.assertTrue(all(len(desc)>20 for topic in TOPICS for _,desc in topic.entries))
if __name__=='__main__':unittest.main()
