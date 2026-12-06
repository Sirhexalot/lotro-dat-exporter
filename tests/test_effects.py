"""Every effect that sets and traits reference must carry its client name."""
import html
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from lotro_dat_exporter.catalogue import effects as effects_module

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LIBRARIES = Path('/Users/adrian/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
DATA = Path.home() / 'Developer/Lotro/lotro-data'


class EffectsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not LIBRARIES.is_dir() or not (DATA / 'sets-raw.jsonl').is_file():
            raise unittest.SkipTest('jars or raw dumps not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'effects-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_effects.py'),
                            '--client', str(CLIENT), '--libraries', str(LIBRARIES),
                            '--sets', str(DATA / 'sets-raw.jsonl'),
                            '--traits', str(DATA / 'traits-raw.json'),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            effects_module.build(raw, work / 'effects.json')
            cls.effects = {str(entry['id']): entry for entry in
                           json.loads((work / 'effects.json').read_text(encoding='utf-8'))['effects']}

    def test_names_match_the_lore_files(self):
        self.assertEqual(len(self.effects), 1230)
        for name in ('sets.xml', 'traits.xml'):
            path = LORE / name
            if not path.is_file():
                continue
            text = path.read_text(encoding='utf-8')
            for ident, expected in re.findall(r'<effect id="(\d+)" name="([^"]*)"', text):
                entry = self.effects.get(ident)
                self.assertIsNotNone(entry, '%s/%s missing' % (name, ident))
                self.assertEqual(entry['name']['en'], html.unescape(expected),
                                 '%s/%s' % (name, ident))

    def test_details(self):
        entry = self.effects['1879098038']
        self.assertEqual(entry['name']['de'], 'Schatten zerstreuen')
        self.assertEqual(entry['name']['en'], 'Disperse Shadow')
        self.assertTrue(entry['icon'])


if __name__ == '__main__':
    unittest.main()
