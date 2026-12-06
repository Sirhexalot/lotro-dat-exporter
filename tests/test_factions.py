"""Factions: tiers and thresholds against Companion's factions.xml."""
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from llb.catalogue import factions as factions_module

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
DATA = Path.home() / 'Developer/Lotro/lotro-data'
INVENTORY = DATA / 'full-dat-en-de-fr-2026-11-03/inventory.tsv'

# Factions the client carries but Companion's file does not (TBD/admin).
EXTRA = {'7000A443', '7000A444', '70026B1B', '700487ED', '7004882A', '7004E304'}


class FactionsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not INVENTORY.is_file() or not (LORE / 'factions.xml').is_file():
            raise unittest.SkipTest('inventory or lore not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'factions-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_factions.py'),
                            '--client', str(CLIENT), '--inventory', str(INVENTORY),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            factions_module.build(raw, work / 'factions.json')
            payload = json.loads((work / 'factions.json').read_text(encoding='utf-8'))
        cls.factions = {'%08X' % entry['id']: entry
                        for entry in payload['factions'].values()}
        cls.xml = {'%08X' % int(element.get('id')): element
                   for element in ET.parse(LORE / 'factions.xml').getroot()
                   if element.get('id')}

    def test_every_lore_faction_is_covered(self):
        self.assertEqual(len(self.factions), 114)
        missing = [ident for ident in self.xml if ident not in self.factions]
        self.assertEqual(missing, [])
        self.assertEqual({ident for ident in self.factions if ident not in self.xml},
                         EXTRA)

    def test_tiers_and_thresholds_match(self):
        for ident, element in self.xml.items():
            entry = self.factions[ident]
            expected = [(int(level.get('tier')), int(level.get('requiredReputation')))
                        for level in element.findall('level')]
            actual = [(row['tier'], row['required_reputation'])
                      for row in entry['tiers']]
            self.assertEqual(actual, expected, ident)

    def test_name_and_range(self):
        faction = self.factions['%08X' % 1879091345]
        self.assertEqual(faction['name']['en'], 'The Mathom Society')
        self.assertEqual(faction['lowest_tier'], 1)
        self.assertEqual(faction['initial_tier'], 3)
        self.assertEqual(faction['highest_tier'], 7)
        self.assertEqual(faction['tiers'][:3], [
            {'tier': 1, 'required_reputation': 0},
            {'tier': 2, 'required_reputation': 10000},
            {'tier': 3, 'required_reputation': 20000}])


if __name__ == '__main__':
    unittest.main()
