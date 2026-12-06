"""The client set names must match the localised labels."""
import html
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from lotro_dat_exporter.catalogue import item_sets

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LIBRARIES = Path('/Users/adrian/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
STATS = Path.home() / 'Developer/Lotro/lotro-data/stats.json'


class ItemSetsTest(unittest.TestCase):
    def test_count_and_names(self):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            self.skipTest('LOTRO client not installed')
        if not LIBRARIES.is_dir() or not STATS.is_file():
            self.skipTest('jars or stats not present')
        with tempfile.TemporaryDirectory() as folder:
            raw = Path(folder) / 'sets-raw.jsonl'
            subprocess.run([sys.executable, str(HERE / 'export_item_sets.py'),
                            '--client', str(CLIENT), '--libraries', str(LIBRARIES),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            neutral = item_sets.build(raw, STATS, Path(folder) / 'item-sets.json')
        self.assertEqual(neutral['count'], 2223)
        by_id = {entry['id']: entry for entry in neutral['sets']}
        for lang in ('de', 'en', 'fr'):
            path = LORE / 'labels' / lang / 'itemsSets.xml'
            if not path.is_file():
                continue
            labels = {}
            for key, value in re.findall(r'<label key="(-?\d+)" value="([^"]*)"',
                                         path.read_text(encoding='utf-8')):
                text = html.unescape(value).replace('&#10;', '\n').split('\n', 1)[0]
                labels['%08X' % int(key)] = text
            differences = [ident for ident, text in labels.items()
                           if ident in by_id
                           and text != (by_id[ident]['name'].get(lang) or '').split('\\n')[0]]
            self.assertEqual(differences, [], '%s names differ: %s' % (lang, differences[:3]))


if __name__ == '__main__':
    unittest.main()
