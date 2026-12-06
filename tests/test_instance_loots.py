"""Instance loot: the custom skirmish tables, row for row."""
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from lotro_dat_exporter.catalogue import instance_loots as loot_module

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
CACHE = Path.home() / '.cache' / 'llb-instanz-beute/instanceLoots.xml'
DATA = Path.home() / 'Developer/Lotro/lotro-data'
INVENTORY = DATA / 'full-dat-en-de-fr-2026-11-03/inventory.tsv'


class InstanceLootTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not INVENTORY.is_file() or not CACHE.is_file() or not (DATA / 'containers.json').is_file():
            raise unittest.SkipTest('inventory, containers or lore dump not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'instance-loots-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_instance_loots.py'),
                            '--client', str(CLIENT), '--inventory', str(INVENTORY),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            loot_module.build(raw, DATA / 'containers.json',
                              work / 'instance-loots.json')
            payload = json.loads((work / 'instance-loots.json').read_text(encoding='utf-8'))
        cls.tables = payload['tables']
        cls.ours = {}
        for table in cls.tables:
            for instance in table['instances']:
                cls.ours.setdefault(instance['id'], []).extend(instance['loot'])
        cls.xml = {}
        for table in ET.parse(CACHE).getroot():
            for instance in table:
                rows = [{name: int(value) for name, value in row.attrib.items()}
                        for row in instance]
                cls.xml.setdefault(int(instance.get('id')), []).extend(rows)

    def test_tables_are_the_referenced_ones(self):
        self.assertEqual([table['id'] for table in self.tables],
                         [1879174480, 1879187116, 1879187118, 1879187119, 1879187120])

    def test_every_instance_and_row_matches(self):
        self.assertEqual(sorted(self.ours), sorted(self.xml))
        checked = 0
        for ident, rows in self.xml.items():
            self.assertEqual(rows, self.ours[ident], ident)
            checked += len(rows)
        self.assertEqual(checked, 5099)

    def test_parameters(self):
        first = self.ours[1879156619][0]
        self.assertEqual(first, {'trophyListId': 1879194188, 'minDifficulty': 1,
                                 'maxDifficulty': 1, 'minGroupSize': 1,
                                 'maxGroupSize': 3, 'minLevel': 1, 'maxLevel': 29})


if __name__ == '__main__':
    unittest.main()
