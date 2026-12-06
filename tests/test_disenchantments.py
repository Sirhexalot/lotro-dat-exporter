"""Disenchanting: results, names and quantities against disenchantments.xml."""
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from llb.catalogue import disenchantments as module

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
DATA = Path.home() / 'Developer/Lotro/lotro-data'
INVENTORY = DATA / 'full-dat-en-de-fr-2026-11-03/inventory.tsv'

# Items the client gave disenchant data after the lore file was generated.
EXTRA = {'70017A8B', '7001BB19', '7001BDBA', '7001C9B3', '7001CA14',
         '70049128', '70049129', '7004912A', '7004912B', '7004912C',
         '7004912D', '7004912E', '7004912F', '70049130', '70049131',
         '70049132', '70049133', '70049134', '70049135', '70049136',
         '70049137', '70053D8F', '7007569A'}


class DisenchantmentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not INVENTORY.is_file() or not (LORE / 'disenchantments.xml').is_file():
            raise unittest.SkipTest('inventory or lore not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'disenchantments-raw.json'
            subprocess.run([sys.executable,
                            str(HERE / 'exporters' / 'export_disenchantments.py'),
                            '--client', str(CLIENT), '--inventory', str(INVENTORY),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            module.build(raw, DATA / 'items-meta.json', work / 'disenchantments.json')
            payload = json.loads((work / 'disenchantments.json').read_text(encoding='utf-8'))
        cls.entries = {'%08X' % entry['source']: entry for entry in payload['entries']}
        cls.xml = list(ET.parse(LORE / 'disenchantments.xml').getroot().iter('disenchantment'))

    def test_every_lore_row_matches(self):
        for row in self.xml:
            ident = '%08X' % int(row.get('sourceItemId'))
            entry = self.entries[ident]
            if row.get('trophyListId'):
                self.assertEqual(str(entry.get('trophy_list')), row.get('trophyListId'), ident)
                continue
            self.assertEqual(str(entry.get('result')), row.get('resultItemId'), ident)
            self.assertEqual(str(entry.get('quantity')), row.get('quantity'), ident)
            self.assertEqual((entry.get('result_name') or {}).get('en'),
                             row.get('name'), ident)

    def test_extra_items_are_the_known_set(self):
        self.assertEqual(len(self.xml), 27333)
        extra = {ident for ident in self.entries
                 if ident not in {'%08X' % int(row.get('sourceItemId')) for row in self.xml}}
        self.assertEqual(extra, EXTRA)


if __name__ == '__main__':
    unittest.main()
