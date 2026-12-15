"""Client geography completeness: every client area row is accounted for.

The client has 679 class-690 area rows (606 names, 52 names repeated over 73
extra rows, 15 test/placeholder rows). The catalogue keeps 8 regions, 78 zones
and maps every playable client area under its client territory's zone; the new
`areas.json` keeps every client row with its id, localized names, territory,
region, icon and merge/hidden status.
"""
import json
import os
import unittest
from collections import Counter, defaultdict
from pathlib import Path

from llb.catalogue import areas

ROOT = Path(__file__).resolve().parents[1]
DATA = Path.home() / 'Developer/Lotro/lotro-data'
RAW = DATA / 'full-dat-en-de-fr-2026-12-09/areas.json'
BUILD = Path(os.environ.get('MQL_AREA_CATALOGUE',
                            Path.home() / '.cache/llb-dist/epic-2026-12-15'))
CATALOGUE = BUILD / 'catalogue.json'
AREAS_JSON = BUILD / 'areas.json'


class ClientGeographyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not RAW.is_file():
            raise unittest.SkipTest('area export not present')
        if not CATALOGUE.is_file() or not AREAS_JSON.is_file():
            raise unittest.SkipTest('area migration build not present: %s' % BUILD)
        cls.raw = json.loads(RAW.read_text(encoding='utf-8'))
        cls.catalogue = json.loads(CATALOGUE.read_text(encoding='utf-8'))
        cls.areas = json.loads(AREAS_JSON.read_text(encoding='utf-8'))
        cls.tree = {entry['key']: entry for entry in cls.catalogue['area_tree']}
        cls.area_rows = cls.areas['areas']
        cls.raw_ids = sorted(record['id'].upper()
                             for record in cls.raw if record.get('class_index') == 690)

    def test_client_counts(self):
        counts = self.areas['counts']
        self.assertEqual(counts['regions'], 5)
        self.assertEqual(counts['territories'], 86)
        self.assertEqual(counts['territory_names'], 82)
        self.assertEqual(counts['areas'], 679)
        self.assertEqual(counts['area_names'], 606)
        self.assertEqual(counts['duplicate_names'], 52)
        self.assertEqual(counts['duplicate_extra_rows'], 73)
        self.assertEqual(counts['hidden'], 15)
        self.assertEqual(counts['hidden_test'], 6)
        self.assertEqual(counts['hidden_placeholder'], 9)
        self.assertEqual(counts['assigned'], 611)
        self.assertEqual(counts['duplicate'], 53)
        self.assertEqual(counts['assigned_to_area'], 602)
        self.assertEqual(counts['assigned_to_zone'], 9)
        self.assertEqual(counts['duplicate_to_area'], 49)
        self.assertEqual(counts['duplicate_to_zone'], 4)
        self.assertEqual(counts['merged_into_zone_zones'], 9)
        self.assertEqual(counts['merged_into_zone_rows'], 13)
        self.assertEqual(counts['tree_area_nodes'], 610)
        self.assertEqual(counts['hidden_in_tree'], 8)
        self.assertEqual(counts['unmapped_hidden'], 7)
        self.assertEqual(counts['area_tree_assigned_rows'], 672)
        self.assertEqual(sum(row['status'] == 'assigned'
                             for row in self.area_rows.values()), 611)
        self.assertEqual(sum(row['status'] == 'duplicate'
                             for row in self.area_rows.values()), 53)
        self.assertEqual(sum(row['status'] == 'hidden'
                             for row in self.area_rows.values()), 15)

    def test_all_679_rows_are_explicitly_accounted_for(self):
        self.assertEqual(sorted(self.area_rows), self.raw_ids)
        for aid, row in self.area_rows.items():
            self.assertEqual(row['id'], aid)
            self.assertIn(row['status'], ('assigned', 'duplicate', 'hidden'))
            self.assertIn(row['territory'], self.areas['territories'])
            self.assertIn(row['region'], self.areas['regions'])
            self.assertEqual(set(row['name']), {'de', 'en', 'fr'})
            self.assertIsInstance(row['icon'], (int, type(None)))
            if row['status'] == 'hidden':
                self.assertIs(row['hidden'], True)
                self.assertIn(row['hidden_reason'], ('test', 'placeholder'))
                if row.get('tree_key'):
                    node = self.tree[row['tree_key']]
                    self.assertTrue(node.get('hidden'), row['tree_key'])
                    self.assertEqual(node.get('hidden_reason'), row['hidden_reason'])
            else:
                self.assertIs(row['hidden'], False)
                self.assertTrue(row.get('tree_key'), aid)
                node = self.tree[row['tree_key']]
                self.assertNotIn('hidden', node)
                self.assertIn(aid, node['client_ids'])
            if row['status'] == 'duplicate':
                self.assertIn(row.get('duplicate_of'), self.area_rows)
                canonical = self.area_rows[row['duplicate_of']]
                self.assertEqual(canonical['status'], 'assigned')
                self.assertEqual(canonical['tree_key'], row['tree_key'])
            if row.get('merged_into'):
                self.assertTrue(row['merged_into'].startswith('zone:'))
                self.assertEqual(row['tree_key'], row['merged_into'])

    def test_tree_client_ids_partition_the_mapped_rows(self):
        mapped_tree_ids = Counter()
        for node in self.tree.values():
            for client_id in node.get('client_ids') or []:
                mapped_tree_ids[client_id] += 1
        expected = {aid for aid, row in self.area_rows.items()
                    if row.get('tree_key')}
        self.assertEqual(set(mapped_tree_ids), expected)
        self.assertEqual(set(mapped_tree_ids.values()), {1})
        self.assertEqual(len(expected), 672)
        unmapped = {aid for aid, row in self.area_rows.items()
                    if not row.get('tree_key')}
        self.assertEqual(len(unmapped), 7)
        self.assertEqual({self.area_rows[aid]['hidden_reason'] for aid in unmapped},
                         {'test', 'placeholder'})
        self.assertEqual(
            {self.area_rows[aid]['name']['en'] for aid in unmapped},
            {'Seamia East', 'Seamia West', 'TBD - HITHAEGLIR WEST',
             'TBD - HITHAEGLIR CENTRAL NORTH', 'TBD - HITHAEGLIR EAST',
             'TBD - HITHAEGLIR CENTRAL SOUTH', 'TBD - HITHAEGLIR SOUTHERN PASS'})

    def test_metadata_for_regions_and_territories(self):
        self.assertEqual(set(self.areas['regions']), {
            '70000658', '7000F153', '7006613F', '70066140', '70074545'})
        self.assertEqual(self.areas['regions']['70066140']['name'],
                         {'de': 'Gondor (schlachtgezeichnet)',
                          'en': 'Gondor (After Battle)',
                          'fr': 'Gondor (après la bataille)'})
        angmar = [(tid, row) for tid, row in self.areas['territories'].items()
                  if row['name']['en'] == 'Angmar']
        self.assertEqual({tid for tid, _ in angmar}, {'70003D4C', '70063D3F'})
        self.assertTrue(all(row['zone'] == 'zone:Angmar' for _, row in angmar))
        hithaeglir = self.areas['territories']['7006DD18']
        self.assertIsNone(hithaeglir['zone'])
        self.assertEqual(self.areas['regions']['70066140']['number'], 4)

    def test_duplicates_merge_into_the_canonical_client_id(self):
        # Helm's Deep has nine client rows: eight in Rohan - Westemnet merge
        # into one node, one more belongs to Westfold as its own node.
        helm = [row for row in self.area_rows.values()
                if row['name']['en'] == "Helm's Deep"]
        self.assertEqual(len(helm), 9)
        westemnet = [row for row in helm
                     if row['zone'] == 'zone:Rohan - Westemnet']
        westfold = [row for row in helm if row['zone'] == 'zone:Westfold']
        self.assertEqual((len(westemnet), len(westfold)), (8, 1))
        canonical = next(row for row in westemnet if row['status'] == 'assigned')
        self.assertEqual(canonical['id'], '7003AEC1')
        self.assertEqual(self.tree[canonical['tree_key']]['client_ids'],
                         sorted(row['id'] for row in westemnet))
        self.assertTrue(all(row.get('duplicate_of') == canonical['id']
                            for row in westemnet if row is not canonical))
        self.assertEqual(westfold[0]['status'], 'assigned')
        # Two Angmar territories share one zone and merge Carn Dûm.
        carn = [row for row in self.area_rows.values()
                if row['name']['en'] == 'Carn Dûm']
        self.assertEqual(len(carn), 3)
        self.assertEqual({row['territory'] for row in carn},
                         {'70003D4C', '70063D3F'})
        self.assertEqual(sum(row['status'] == 'duplicate' for row in carn), 2)

    def test_self_named_client_areas_merge_into_their_zone_node(self):
        for zone_name in ('Agarnaith', 'Eastfold', 'Elderslade', 'Erebor',
                          'Lhingris', 'Lossarnach', 'Ringló Vale',
                          'Sûg Nidar, the Fearwater', 'Westfold'):
            zone_key = 'zone:' + zone_name
            self.assertIn(zone_key, self.tree)
            self.assertTrue(self.tree[zone_key].get('client_ids'))
            self.assertTrue(self.tree[zone_key].get('icon'))
            self.assertNotIn('hidden', self.tree[zone_key])
            self.assertNotIn('area:%s:%s' % (zone_name, zone_name), self.tree)
        # The 13 client rows merge into 9 zone nodes (4 duplicate rows).
        merged = [row for row in self.area_rows.values() if row.get('merged_into')]
        self.assertEqual(len(merged), 13)
        self.assertTrue(all(row['tree_key'] == row['merged_into'] for row in merged))

    def test_hidden_test_and_placeholder_rows(self):
        hidden = {row['name']['en']: row for row in self.area_rows.values()
                  if row['status'] == 'hidden'}
        self.assertEqual(len(hidden), 15)
        self.assertEqual(hidden['Test']['hidden_reason'], 'test')
        self.assertEqual(hidden['Eyes and Guard Tavern']['hidden_reason'], 'test')
        self.assertEqual(hidden['Mount Test Area']['hidden_reason'], 'test')
        self.assertEqual(hidden['Skirmish-ville']['hidden_reason'], 'test')
        self.assertEqual(hidden['Seamia East']['hidden_reason'], 'test')
        self.assertEqual(hidden['Unexplored Territory']['hidden_reason'], 'placeholder')
        self.assertEqual(hidden['NAME_ME - Amon Lhaw']['hidden_reason'], 'placeholder')
        self.assertEqual(hidden['TBD - HITHAEGLIR EAST']['hidden_reason'], 'placeholder')
        self.assertEqual(hidden['the shadows...']['hidden_reason'], 'placeholder')
        for name in ('Test', 'Eyes and Guard Tavern', 'Mount Test Area',
                     'Skirmish-ville', 'Unexplored Territory',
                     'NAME_ME - Amon Lhaw', 'the shadows...'):
            node = self.tree[hidden[name]['tree_key']]
            self.assertTrue(node.get('hidden'))
            self.assertEqual(node.get('hidden_reason'), hidden[name]['hidden_reason'])
        self.assertIsNone(hidden['Seamia East']['tree_key'])
        self.assertIsNone(hidden['TBD - HITHAEGLIR EAST']['tree_key'])

    def test_icons_and_client_ids_on_area_tree_nodes(self):
        canonic = {row['tree_key']: row for row in self.area_rows.values()
                   if row['status'] in ('assigned', 'hidden') and row.get('tree_key')}
        for row in self.area_rows.values():
            node = self.tree.get(row.get('tree_key'))
            if not node:
                continue
            self.assertTrue(node.get('client_ids'))
            self.assertTrue(all(len(client_id) == 8 for client_id in node['client_ids']))
            self.assertTrue(all(client_id == client_id.upper()
                                for client_id in node['client_ids']))
            # One tree node carries the icon of its canonical client row; a
            # duplicate row can carry a different icon of its own sub-map.
            canonical = canonic[row['tree_key']]
            if canonical['icon']:
                self.assertEqual(node['icon'], canonical['icon'], row['id'])

    def test_client_multizone_assignments_are_complete(self):
        def zones(name):
            return {node['parent'][5:] for node in self.tree.values()
                    if node['key'].startswith('area:') and
                    node['labels'].get('en') == name}

        self.assertEqual(zones('Edoras'), {'Eastfold', 'Rohan - Westemnet'})
        self.assertEqual(zones('Rhosgobel'), {'Mirkwood', 'The Vales of Anduin'})
        self.assertEqual(zones('Torech Ungol'), {'Mordor', 'Imlad Morgul'})
        self.assertEqual(zones('Dagorlad'), {'The Wastes', 'Anórien (After Battle)'})
        self.assertEqual(zones('Emyn Duir'), {'Mordor', 'Mordor Besieged'})
        self.assertEqual(zones('Cirith Ungol'),
                         {'Imlad Morgul', 'Mordor', 'Old Anórien'})
        self.assertEqual(zones('Minas Tirith'),
                         {'Anórien', 'Far Anórien', 'Old Anórien'})

    def test_azanulbizar_orphans_now_have_their_zone_parent(self):
        zone = 'zone:Tales of Yore: Azanulbizar'
        self.assertIn(zone, self.tree)
        nodes = [node for node in self.tree.values()
                 if node['key'].startswith('area:Tales of Yore: Azanulbizar:')]
        self.assertEqual(len(nodes), 2)
        for node in nodes:
            self.assertEqual(node['parent'], zone)
            self.assertTrue(node.get('client_ids'))
        # The duplicate T.A. 2799 row merges into one node.
        node2799 = next(node for node in nodes
                        if node['labels']['en'] == 'Azanulbizar, T.A. 2799')
        self.assertEqual(len(node2799['client_ids']), 2)


if __name__ == '__main__':
    unittest.main()
