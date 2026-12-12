"""Loot tables: kinds, entries, weights, chances and filters."""
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from llb.catalogue import loot as loot_module

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
DATA = Path.home() / 'Developer/Lotro/lotro-data'
INVENTORY = DATA / 'full-dat-en-de-fr-2026-11-03/inventory.tsv'

# Tables the client edited after the lore file was generated: items were
# replaced, so the entry lists differ. The client's records were read again on
# 12.12.2026:
# - 700330A4 (itemsTable): 24 entries where the lore file has 20. Entry
#   1879245611 (weight 10) is replaced by 1879417478 (weight 10), four weight-5
#   entries 1879530600/1879530604/1879530613/1879530641 are added, and the
#   weight of 1879224343 dropped from 200 to 190.
# - 700775BE (trophyList): 9 entries where the lore file has 10. The
#   Golden Beryl entry (1879510016) is gone; the client's record has 9 rows.
# - 700775BF (trophyList): 12 entries where the lore file has 11. Golden Beryl
#   (1879510016) is replaced by a second Delothlín Crystal (1879537031); the
#   drop frequencies differ as well.
# The export follows the client, so these tables are not compared entry by
# entry; their kind and presence still are.
DRIFT = {'700330A4', '700775BE', '700775BF',
         '7005057F', '700505A3', '700505C2', '700505EB', '700505F9', '70050601',
         '700513E8', '700773C3', '700773C4', '700777F9', '700777FC', '700777FE',
         '70077800'}
ENTRY_TAGS = {'itemsTable': 'itemsTableEntry', 'trophyList': 'trophyListEntry',
              'treasureList': 'treasureListEntry',
              'weightedTreasureTable': 'weightedTreasureTableEntry',
              'relicsList': 'relicsListEntry'}


def number(value, cast=float):
    try:
        return cast(value)
    except (TypeError, ValueError):
        return None


def truth(value):
    return value in ('1', 'true')


class LootTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not INVENTORY.is_file() or not (LORE / 'loots.xml').is_file():
            raise unittest.SkipTest('inventory or lore not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'loot-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_loot.py'),
                            '--client', str(CLIENT), '--inventory', str(INVENTORY),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            loot_module.build(raw, DATA / 'items-meta.json', loot_module.TABLES,
                              work / 'loot-tables.json',
                              inventory_path=INVENTORY)
            payload = json.loads((work / 'loot-tables.json').read_text(encoding='utf-8'))
        cls.tables = payload['tables']
        cls.frequency = payload['frequency']
        cls.xml = {('%08X' % int(element.get('id')), element.tag): element
                   for element in ET.parse(LORE / 'loots.xml').getroot()}

    def test_every_lore_table_is_covered(self):
        self.assertEqual(len(self.tables), 25007)
        missing = [key for key in self.xml if key[0] not in self.tables]
        self.assertEqual(missing, [])
        for (ident, tag), _ in self.xml.items():
            self.assertEqual(self.tables[ident]['kind'], tag, ident)

    def test_entries_match(self):
        checked = 0
        for (ident, tag), element in self.xml.items():
            if ident in DRIFT or tag in ('filteredTrophyTable', 'relicsTreasureGroup'):
                continue
            entries = [dict(entry.attrib) for entry in element.findall(ENTRY_TAGS[tag])]
            ours = self.tables[ident]['entries']
            self.assertEqual(len(entries), len(ours), ident)
            for expected, actual in zip(entries, ours):
                if tag == 'itemsTable':
                    ok = (int(expected['itemId']) == actual.get('itemId')
                          and number(expected['weight'], int) == actual.get('weight')
                          and int(expected.get('quantity') or 1) == actual.get('quantity', 1))
                elif tag == 'treasureList':
                    ok = (int(expected['treasureGroupProfileId'])
                          == actual.get('treasureGroupProfileId')
                          and number(expected['weight'], int) == actual.get('weight'))
                elif tag == 'weightedTreasureTable':
                    ok = (int(expected['trophyListId']) == actual.get('trophyListId')
                          and number(expected['weight'], int) == actual.get('weight'))
                elif tag == 'trophyList':
                    ok = (abs(number(expected['dropFrequency'])
                              - (actual.get('dropFrequency') if actual.get('dropFrequency')
                                 is not None else -1)) < 1e-9
                          and int(expected.get('itemId') or 0) == (actual.get('itemId') or 0)
                          and int(expected.get('treasureGroupProfileId') or 0)
                          == (actual.get('treasureGroupProfileId') or 0)
                          and int(expected.get('quantity') or 1) == actual.get('quantity', 1)
                          and truth(expected.get('groupDrop') or '0')
                          == bool(actual.get('groupDrop')))
                else:
                    ok = (abs(number(expected['dropFrequency'])
                              - (actual.get('dropFrequency') if actual.get('dropFrequency')
                                 is not None else -1)) < 1e-9
                          and int(expected.get('relicId') or 0) == (actual.get('relicId') or 0)
                          and int(expected.get('relicsTreasureGroupId') or 0)
                          == (actual.get('relicsTreasureGroupId') or 0))
                self.assertTrue(ok, '%s/%s: %s != %s' % (tag, ident, expected, actual))
                checked += 1
        self.assertGreater(checked, 120000)

    def test_filters_and_relic_groups(self):
        entry = None
        for element in self.xml:
            if element[1] != 'filteredTrophyTable':
                continue
            table = self.tables[element[0]]
            for row in table['entries']:
                if row.get('trophyListId') == 1879333150:
                    entry = row
        self.assertEqual(entry['requiredClass'], 'Beorning')
        self.assertEqual(entry['requiredDifficulty'], 1)
        self.assertEqual(entry['minLevel'], 105)
        self.assertEqual(entry['maxLevel'], 120)
        group = self.tables['%08X' % 1879114461]
        self.assertEqual(group['entries'][:2], [{'count': 3, 'weight': 20},
                                                {'count': 4, 'weight': 30}])
        self.assertEqual(self.frequency['4'], 1.0)
        self.assertEqual(self.frequency['23'], 0.5)


if __name__ == '__main__':
    unittest.main()
