"""Mobs: the client's creature records, field for field against mobs.xml."""
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from llb.catalogue import mobs as mobs_module
from llb.catalogue import factions as factions_module

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
DATA = Path.home() / 'Developer/Lotro/lotro-data'
# The inventory has to come from the client patch under test: the 2026-11-03
# inventory still lists four records that the 2026-12-09 client no longer has,
# and the exporter stops on the first one it cannot read.
INVENTORY = DATA / 'full-dat-en-de-fr-2026-12-09/inventory.tsv'

# Creature records the client added after the lore file was generated
# (2026-11-01): two Brockhounds, a Shadow of Nûlbanath, two Doves of Courtly
# Splendour, a Hedgehog and a Reindeer. They exist only in the client, so the
# lore file cannot check their fields.
NEW = {'70077824', '70077833', '70077C19', '70077FEA', '70077FEB', '70077FEC',
       '7007808F'}

# Records the client removed after the lore file was generated: Brorda,
# Haereldir, Wynflad and Bhôd-buri-Mêj of division 181. The same names still
# stand under other record ids.
GONE = {'700756B8', '700756BF', '700756C0', '700756C1'}

# Records the client re-classified after the lore file was generated
# (filter 2 -> 6, moved species/genus, four renamed, one loot flag).
DRIFT = {'700115EE', '700115EF', '700115F0', '700115F2', '700115F3', '700115F4',
         '700115F5', '700115F6', '700115F7', '700115F8', '700115F9', '700115FA',
         '70012CC7', '70012CC8', '70017D79', '70042716', '70060C7D', '70060C80',
         '700756B3', '700756BB', '70075997', '70075999', '7007599A',
         '7007599B', '7007599C', '7007599D', '7007599F', '700759A0', '700759A2',
         '700759A3', '700759A4', '70075CD5', '70075CE6', '70075F9B', '70076BF4',
         '70076BFB', '70076BFF', '700775E0', '700775E1'}


def expected(entry):
    """The attrs Companion's mobs.xml carries for one record."""
    attrs = {'id': str(entry['id']), 'name': entry['name']['en']}
    if entry.get('division'):
        attrs['division'] = str(entry['division'])
    if entry.get('alignment'):
        attrs['alignment'] = str(entry['alignment'])
    if entry.get('class'):
        attrs['class'] = str(entry['class'])
    if entry.get('class_filter'):
        attrs['classFilter'] = str(entry['class_filter'])
    if entry['genus']:
        attrs['genus'] = ','.join(str(code) for code in entry['genus'])
    if entry.get('species') is not None:
        attrs['species'] = str(entry['species'])
    if entry.get('sub_species') is not None:
        attrs['subSpecies'] = str(entry['sub_species'])
    loot = entry.get('loot')
    if loot:
        for key, name in (('barter_trophy_list', 'barterTrophyListId'),
                          ('reputation_trophy_list', 'reputationTrophyListId'),
                          ('treasure_list', 'treasureListId'),
                          ('trophy_list', 'trophyListId')):
            if loot.get(key):
                attrs[name] = str(loot[key])
        if not loot['generates_trophy']:
            attrs['generatesTrophy'] = 'false'
        if not loot['remote_lootable']:
            attrs['remoteLootable'] = 'false'
    return attrs


class MobsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not INVENTORY.is_file() or not (LORE / 'mobs.xml').is_file():
            raise unittest.SkipTest('inventory or lore not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'mobs-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_mobs.py'),
                            '--client', str(CLIENT), '--inventory', str(INVENTORY),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            factions_module.build(DATA / 'factions-raw.json', work / 'factions.json')
            mobs_module.build(raw, DATA / 'loot-tables.json', work / 'mobs.json',
                              enums_path=DATA / 'enums/enum-names.json',
                              factions_path=work / 'factions.json')
            payload = json.loads((work / 'mobs.json').read_text(encoding='utf-8'))
        cls.mobs = {str(entry['id']): entry for entry in payload['mobs'].values()}
        cls.xml = {mob.get('id'): mob.attrib
                   for mob in ET.parse(LORE / 'mobs.xml').getroot()}

    def test_every_lore_mob_is_covered(self):
        self.assertEqual(len(self.mobs), 20838)
        # The lore file and the payload both key by decimal record id.
        expected_ids = set(self.xml) - {'%d' % int(ident, 16) for ident in GONE}
        expected_ids |= {'%d' % int(ident, 16) for ident in NEW}
        self.assertEqual(sorted(self.mobs), sorted(expected_ids))

    def test_every_field_matches(self):
        checked = 0
        for ident, element in self.xml.items():
            if '%08X' % int(ident) in GONE:
                continue
            if '%08X' % int(ident) in DRIFT:
                continue
            self.assertEqual(expected(self.mobs[ident]), element, ident)
            checked += 1
        self.assertEqual(checked, 20835 - len(GONE) - len(DRIFT))

    def test_drift_is_the_known_set(self):
        differing = {'%08X' % int(ident) for ident, element in self.xml.items()
                     if '%08X' % int(ident) not in GONE
                     and expected(self.mobs[ident]) != element}
        self.assertEqual(differing, DRIFT)

    def test_names_and_classification(self):
        golodir = self.mobs['1879048290']
        self.assertEqual(golodir['name']['en'], 'Golodir')
        self.assertEqual(golodir['genus'], [3])
        self.assertEqual(golodir['species'], 23)
        self.assertEqual(golodir['sub_species'], 132)
        self.assertEqual(golodir['division'], 11)
        self.assertEqual(golodir['genus_labels'][0]['name']['en'], 'Man')
        self.assertEqual(golodir['species_label']['name']['en'], 'Man')
        self.assertEqual(golodir['class_label']['name']['en'], 'Melee')
        self.assertEqual(golodir['alignment_label']['name']['en'], 'Good')
        self.assertEqual(golodir['gender'], 'male')
        self.assertIs(golodir['trophies'], False)

    def test_labels_gender_and_faction(self):
        female = next(entry for entry in self.mobs.values()
                      if entry.get('name', {}).get('en') == 'Achas')
        self.assertEqual(female['gender'], 'female')
        self.assertTrue(female['trophies'])
        with_faction = [entry for entry in self.mobs.values() if entry.get('faction')]
        self.assertTrue(with_faction)
        self.assertTrue(all(entry['faction']['name']['en'] for entry in with_faction))


class MobAreasTest(unittest.TestCase):
    def test_areas_are_unique_places_areas_with_localized_names(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            (work / 'raw.json').write_text(json.dumps({'mobs': {
                '70000001': {'Name': {'value': 'Placed', 'texts': {'en': 'Placed'}},
                             'Agent_Genus': 0},
                '70000002': {'Name': {'value': 'Unplaced', 'texts': {'en': 'Unplaced'}},
                             'Agent_Genus': 0},
            }}), encoding='utf-8')
            (work / 'loot.json').write_text('{"tables": {}}', encoding='utf-8')
            (work / 'positions.jsonl').write_text(
                json.dumps({'did': '70000001', 'layer': 0, 'region': 1,
                            'block_x': 2, 'block_y': 3, 'cell': '00000000',
                            'instance': 0, 'longitude': 1.0, 'latitude': 2.0}) + '\n'
                + json.dumps({'did': '70000001', 'layer': 0, 'region': 1,
                              'block_x': 2, 'block_y': 4, 'cell': '00000000',
                              'instance': 0, 'longitude': 1.5, 'latitude': 2.5}) + '\n',
                encoding='utf-8')
            (work / 'landblocks.json').write_text(json.dumps(
                {'regions': {'1': {'2,3': 123, '2,4': 123}}}), encoding='utf-8')
            (work / 'geo-areas.json').write_text(json.dumps({'areas': {
                '123': {'id': 123, 'name': {'de': 'Weg', 'en': 'Way', 'fr': 'Chemin'}},
            }}), encoding='utf-8')
            result = mobs_module.build(
                work / 'raw.json', work / 'loot.json', work / 'mobs.json',
                positions_path=work / 'positions.jsonl',
                landblocks_path=work / 'landblocks.json',
                geo_areas_path=work / 'geo-areas.json')
        placed = result['mobs']['70000001']
        self.assertEqual(placed['areas'], [{'id': 123, 'name': {
            'de': 'Weg', 'en': 'Way', 'fr': 'Chemin'}}])
        self.assertNotIn('areas', result['mobs']['70000002'])
        self.assertEqual(result['counts']['with_areas'], 1)


if __name__ == '__main__':
    unittest.main()
