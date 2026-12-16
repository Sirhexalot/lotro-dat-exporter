"""Containers: which loot table an item opens, plus relic containers."""
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from llb.catalogue import containers as containers_module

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
        mismatched = set()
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
                same = (str(actual).lower() == str(expected).lower()
                        if attribute == 'useCharacterForScaling'
                        else str(actual) == str(expected))
                if not same:
                    mismatched.add((ident, attribute, str(actual), str(expected)))
        # One state the Companion lore file still carries and the current client
        # record (Inventory_BindToAccount = 0, no PackageItem_BindAllItemsToAccount)
        # no longer states. The export follows the client; every other attribute
        # still matches the reference exactly, and a new divergence fails here.
        self.assertEqual(mismatched, {('700330A3', 'bindingPolicy', 'None', 'BIND_ON_ACCOUNT')})

    def test_names_and_relics(self):
        self.assertEqual(self.containers['7000D7EF']['name']['en'], 'Black-ash Chest')
        self.assertEqual(self.containers['7000D7EF']['customSkirmishLootTableId'],
                         1879187116)
        relic = self.containers['%08X' % 1879147960]
        self.assertEqual(relic['kind'], 'relics')
        self.assertEqual(relic['relicsListId'], 1879147918)


class DroppedInResolverTest(unittest.TestCase):
    def test_weight_and_drop_frequency(self):
        graph = {
            ('trophyList', '1'): {'kind': 'trophyList', 'entries': [
                {'itemId': 100, 'weight': 1}, {'itemId': 200, 'weight': 3},
                {'itemId': 300, 'dropFrequency': .2}]}}
        rows = containers_module.resolve(graph, 'trophyList', 1)
        self.assertEqual(rows, [('00000064', round(1 / 4.2, 6)),
                                ('000000C8', round(3 / 4.2, 6)),
                                ('0000012C', .2)])

    def test_filtered_conditions_and_tier(self):
        graph = {('filteredTrophyTable', '1'): {'kind': 'filteredTrophyTable',
            'entries': [{'itemId': 10, 'requiredClass': 'Champion'},
                        {'itemId': 20, 'requiredDifficulty': '4'}]}}
        self.assertEqual(containers_module.resolve(
            graph, 'filteredTrophyTable', 1, 'Champion', '3'),
            [('0000000A', 1.0)])
        self.assertEqual(containers_module.resolve(
            graph, 'filteredTrophyTable', 1, 'Champion', '4'),
            [('0000000A', 1.0), ('00000014', 1.0)])

    def test_tier_and_unique_container_item_edges(self):
        self.assertEqual(containers_module.tier('Chest - Tier 5+'), ('5', True))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'containers.json'
            loot = root / 'loot.json'
            items = root / 'items.json'
            classes = root / 'classes.json'
            source.write_text(json.dumps({'containers': {
                '00000001': {'kind': 'items',
                             'name': {'en': 'Test - Tier 3'},
                             'trophyListId': 1, 'treasureListId': 2}}}))
            loot.write_text(json.dumps({'tables': {
                '00000001': {'kind': 'trophyList', 'entries': [
                    {'itemId': 5, 'weight': 1}]},
                '00000002': {'kind': 'treasureList', 'entries': [
                    {'itemId': 5, 'weight': 1}]}}}))
            items.write_text(json.dumps({'items': {'00000001': {
                'name': {'de': 'Test', 'en': 'Test - Tier 3', 'fr': 'Test'}}}}))
            classes.write_text(json.dumps({'classes': []}))
            payload, edges = containers_module.build_dropped_in(
                source, loot, items, classes, root / 'out')
        self.assertEqual(len(edges), 1)
        self.assertEqual(edges[0]['kind'], 'dropped_in')
        self.assertEqual(payload['containers']['00000001']['rows'],
                         [{'item': '00000005', 'chance': 1.0, 'classes': []}])


if __name__ == '__main__':
    unittest.main()
