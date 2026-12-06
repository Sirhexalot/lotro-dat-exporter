"""Containers: which loot table an item opens, plus relic containers."""
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from lotro_dat_exporter.catalogue import containers as containers_module

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
DATA = Path.home() / 'Developer/Lotro/lotro-data'
INVENTORY = DATA / 'full-dat-en-de-fr-2026-11-03/inventory.tsv'

# The client's newer discovery treasure list on an item the lore file does not
# carry as a container.
EXTRA = {'70020E58'}
ATTRIBUTES = ('trophyListId', 'treasureListId', 'filteredTrophyTableId',
              'filteredTrophyTableId2', 'filteredTrophyTableId3',
              'barterTrophyListId', 'weightedTreasureTableId',
              'customSkirmishLootTableId', 'openPolicy', 'bindingPolicy',
              'useCharacterForScaling', 'relicId', 'relicsListId')


class ContainersTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not INVENTORY.is_file() or not (LORE / 'containers.xml').is_file():
            raise unittest.SkipTest('inventory or lore not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'containers-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_containers.py'),
                            '--client', str(CLIENT), '--inventory', str(INVENTORY),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            containers_module.build(raw, DATA / 'loot-tables.json',
                                    work / 'containers.json',
                                    inventory_path=INVENTORY,
                                    items_path=DATA / 'items-meta.json')
            payload = json.loads((work / 'containers.json').read_text(encoding='utf-8'))
        cls.containers = payload['containers']
        cls.xml = {'%08X' % int(element.get('id')): element
                   for element in ET.parse(LORE / 'containers.xml').getroot()}

    def test_every_lore_container_is_covered(self):
        self.assertEqual(len(self.containers), 6263)
        missing = [ident for ident in self.xml if ident not in self.containers]
        self.assertEqual(missing, [])
        extra = {ident for ident in self.containers if ident not in self.xml}
        self.assertEqual(extra, EXTRA)

    def test_kind_and_attributes_match(self):
        for ident, element in self.xml.items():
            ours = self.containers.get(ident)
            self.assertIsNotNone(ours, ident)
            kind = 'relics' if element.tag == 'relicsContainer' else 'items'
            self.assertEqual(ours['kind'], kind, ident)
            for attribute in ATTRIBUTES:
                expected = element.get(attribute)
                actual = ours.get(attribute)
                if expected is None and actual is None:
                    continue
                if attribute == 'useCharacterForScaling':
                    self.assertEqual(str(actual).lower(), str(expected).lower(),
                                     '%s/%s' % (ident, attribute))
                else:
                    self.assertEqual(str(actual), str(expected),
                                     '%s/%s' % (ident, attribute))

    def test_names_and_relics(self):
        self.assertEqual(self.containers['7000D7EF']['name']['en'], 'Black-ash Chest')
        self.assertEqual(self.containers['7000D7EF']['customSkirmishLootTableId'],
                         1879187116)
        relic = self.containers['%08X' % 1879147960]
        self.assertEqual(relic['kind'], 'relics')
        self.assertEqual(relic['relicsListId'], 1879147918)


if __name__ == '__main__':
    unittest.main()
