import unittest
from pathlib import Path
import tempfile
import json
from subtitle_sync import __version__
from subtitle_sync.app_settings import AppSettings,clean,load_settings,save_settings,asset_path
from subtitle_sync.diagnostics import friendly_error

class PolishTests(unittest.TestCase):
    def test_preferences_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'settings.json';wanted=AppSettings(mode='Detailed (word timing)',model='small',language='Japanese',global_offset=1.2,search_advance=.5,search_delay=3,appearance=-.35)
            save_settings(wanted,p);self.assertEqual(load_settings(p),wanted)
            self.assertEqual(set(json.loads(p.read_text())),{'mode','model','language','global_offset','search_advance','search_delay','appearance'})
            self.assertFalse(p.with_suffix('.tmp').exists())
    def test_corrupted_settings_default(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'settings.json';p.write_text('broken');self.assertEqual(load_settings(p),AppSettings())
    def test_invalid_settings_bounded(self):
        p=clean({'mode':'not a mode','model':'bad','appearance':100,'search_delay':-2,'global_offset':'nan','language':'bad','search_advance':99})
        self.assertEqual(p.mode,AppSettings().mode);self.assertEqual(p.model,'base');self.assertEqual(p.language,'Auto detect');self.assertEqual(p.appearance,2);self.assertEqual(p.search_delay,0);self.assertEqual(p.search_advance,15);self.assertEqual(p.global_offset,0)
    def test_missing_preferences_default(self):
        with tempfile.TemporaryDirectory() as d:self.assertEqual(load_settings(Path(d)/'missing.json'),AppSettings())
    def test_error_messages_are_actionable(self):
        for message,word in [('metadata_errors','compatibility'),('subtitle encoding not supported','encoding'),('No speech intervals','dialogue'),('Connection failed','download'),('Permission denied','access'),('Invalid timestamp','subtitle')]:
            title,advice=friendly_error(message);self.assertIn(word,title.lower());self.assertGreater(len(advice),30)
    def test_assets_and_version(self):
        self.assertTrue(asset_path('subtitlesync-header.png').read_bytes().startswith(b'\x89PNG'))
        self.assertTrue(asset_path('subtitlesync-logo.png').read_bytes().startswith(b'\x89PNG'))
        self.assertTrue(asset_path('subtitlesync.ico').read_bytes().startswith(b'\x00\x00\x01\x00'))
        self.assertIn(__version__,asset_path('version_info.txt').read_text())

if __name__=='__main__':unittest.main()
