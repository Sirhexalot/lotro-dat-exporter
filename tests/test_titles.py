"""Titles: name, category and icon, field for field against titles.xml."""
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from llb.catalogue import titles as titles_module

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
DATA = Path.home() / 'Developer/Lotro/lotro-data'
INVENTORY = DATA / 'full-dat-en-de-fr-2026-11-03/inventory.tsv'
ENUMS = DATA / 'enums' / 'enum-names.json'


class TitlesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not INVENTORY.is_file() or not (LORE / 'titles.xml').is_file():
            raise unittest.SkipTest('inventory or lore not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'titles-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_titles.py'),
                            '--client', str(CLIENT), '--inventory', str(INVENTORY),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            titles_module.build(raw, ENUMS, work / 'titles.json')
            payload = json.loads((work / 'titles.json').read_text(encoding='utf-8'))
        cls.titles = {str(entry['id']): entry for entry in payload['titles'].values()}
        cls.xml = {title.get('id'): title.attrib
                   for title in ET.parse(LORE / 'titles.xml').getroot()}

    def test_every_lore_title_is_covered(self):
        self.assertEqual(len(self.titles), 3146)
        self.assertEqual(sorted(self.titles), sorted(self.xml))

    def test_name_category_and_icon_match(self):
        for ident, element in self.xml.items():
            entry = self.titles[ident]
            self.assertEqual(entry['name']['en'] or '', element.get('name') or '', ident)
            self.assertEqual(entry['category'], element.get('category') or '', ident)
            self.assertEqual(str(entry['icon']), element.get('icon') or '', ident)

    def test_option_rendering(self):
        # A kinship rank lists every class choice; the German text is a plain
        # phrase with the same template.
        entry = self.titles['1879180356']
        self.assertTrue(entry['name']['en'].startswith('Eglan / Eglan-soldier'))
        self.assertEqual(self.titles['1879051517']['name']['en'], 'Honorary Shirriff')
        self.assertEqual(self.titles['1879051517']['category'], 'Quest')

    def test_localized_names(self):
        entry = self.titles['1879051517']
        self.assertEqual(entry['name']['de'], 'Ehren-Landbüttel')
        self.assertTrue(entry['name']['fr'])


if __name__ == '__main__':
    unittest.main()
