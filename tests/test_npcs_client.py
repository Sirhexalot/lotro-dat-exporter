"""NPC directory against the client: roles, quests and the full count."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import npcs

HERE = Path(__file__).resolve().parents[1]
DATA = Path.home() / 'Developer/Lotro/lotro-data'
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
CARLO = '70000002'
STABLE_MASTER = '70001112'
TRAINER = '7000006A'
VAULT = '70003B59'


def newest(pattern, name):
    found = sorted(path for path in DATA.glob(pattern) if (path / name).is_file())
    return found[-1] if found else None


def inputs():
    positions = newest('did-positions-*', 'positions.jsonl')
    landblocks = DATA / 'landblock-areas.json'
    givers = DATA / 'quest-giver-names.json'
    classes = Path.home() / '.cache/llb-catalogue/classes.json'
    if positions is None or not landblocks.is_file() or not givers.is_file():
        raise unittest.SkipTest('positions, landblocks or quest-giver names not present')
    if not classes.is_file():
        raise unittest.SkipTest('classes.json from a catalogue build not present')
    return positions / 'positions.jsonl', landblocks, givers, classes


class NpcClientTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        inventory = newest('full-dat-*', 'inventory.tsv')
        if inventory is None:
            raise unittest.SkipTest('client inventory not present')
        cls.positions, landblocks, cls.givers, cls.classes = inputs()
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            cls.raw = work / 'npcs-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_npcs.py'),
                            '--client', str(CLIENT),
                            '--inventory', str(inventory / 'inventory.tsv'),
                            '--ids', ','.join((CARLO, STABLE_MASTER, TRAINER, VAULT)),
                            '--output', str(cls.raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            cls.payload = npcs.build(cls.raw, cls.positions, landblocks,
                                     work / 'npcs.json', cls.givers, cls.classes)
        cls.entries = cls.payload['npcs']

    def test_an_innkeeper_sells_and_gives_quests(self):
        entry = self.entries[CARLO]
        self.assertEqual(entry['name']['de'], 'Karlo Schwarzhain')
        self.assertEqual(entry['title']['en'], 'Tavern Keep')
        self.assertEqual(entry['roles'], ['quest_giver', 'vendor'])
        self.assertEqual(entry['gives'], [1879048195])
        self.assertTrue(entry['part_of'])
        self.assertEqual(len(entry['positions']), 1)

    def test_a_stable_master_is_marked(self):
        entry = self.entries[STABLE_MASTER]
        self.assertIn('stable_master', entry['roles'])
        self.assertIn('quest_giver', entry['roles'])
        self.assertTrue(entry['positions'])

    def test_a_trainer_names_its_class(self):
        entry = self.entries[TRAINER]
        self.assertEqual(entry['trainer']['code'], 172)
        self.assertEqual(entry['trainer']['name']['en'], 'Champion')
        self.assertIn('trainer', entry['roles'])

    def test_a_bank_npc_keeps_its_service_roles(self):
        entry = self.entries[VAULT]
        self.assertIn('vault', entry['roles'])
        self.assertIn('shared_storage', entry['roles'])
        self.assertIn('wardrobe', entry['roles'])


class FullDirectoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = DATA / 'npcs-raw.json'
        if not raw.is_file():
            raise unittest.SkipTest('npcs-raw.json not exported')
        cls.positions, cls.landblocks, cls.givers, cls.classes = inputs()
        with tempfile.TemporaryDirectory() as folder:
            cls.payload = npcs.build(raw, cls.positions, cls.landblocks,
                                     Path(folder) / 'npcs.json', cls.givers, cls.classes)

    def test_every_client_npc_is_in_the_directory(self):
        raw = json.loads((DATA / 'npcs-raw.json').read_text(encoding='utf-8'))
        self.assertEqual(self.payload['counts']['npcs'], raw['count'])
        # 16,935 records of class 1724 in the 2026-12-09 inventory, the same
        # set as npcs-raw.json; the client added 16 after the 12-08 export.
        self.assertEqual(self.payload['counts']['npcs'], 16935)

    def test_every_bestower_has_an_entry(self):
        givers = json.loads(self.givers.read_text(encoding='utf-8'))['givers']
        missing = set(givers) - set(self.payload['npcs'])
        self.assertEqual(missing, set())
        self.assertEqual(self.payload['counts']['bestowers_not_npc'], 625)

    def test_placements_keep_layers_and_area_ids(self):
        # From did-positions-2026-12-09, the newest placement export and the
        # one the 2026-12-09 client produced.
        counts = self.payload['counts']
        self.assertEqual(counts['positions'], 59746)
        self.assertEqual(counts['layered_positions'], 50845)
        self.assertEqual(counts['with_area'], 59744)
        self.assertEqual(counts['placed'], 17197)

    def test_roles_count_the_entries(self):
        counts = self.payload['counts']
        self.assertEqual(counts['quest_givers'], 5325)
        self.assertEqual(counts['vendors'], 1428)
        self.assertEqual(counts['stable_masters'], 443)
        self.assertEqual(counts['trainers'], 266)
        self.assertEqual(counts['vaults'], 29)
        self.assertEqual(counts['shared_storage'], 27)
        self.assertEqual(counts['wardrobe'], 27)
        self.assertEqual(counts['barterers'], 1098)


if __name__ == '__main__':
    unittest.main()
