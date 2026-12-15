"""Area migration: tree shape, legacy aliases, paths, structure and edges."""
import json
import os
import unittest
from collections import Counter
from pathlib import Path

from llb.catalogue import all as catalogue_all
from llb.catalogue import areas as area_model

BUILD = Path(os.environ.get('MQL_AREA_CATALOGUE',
                            Path.home() / '.cache/llb-dist/epic-2026-12-15'))
CATALOGUE = BUILD / 'catalogue.json'
AREAS_JSON = BUILD / 'areas.json'

EXPECTED_ALIASES = {
    'area:Central Gondor:Dor-en-Ernil': 'area:Belfalas & Dor-en-Ernil:Dor-en-Ernil',
    'area:Central Gondor:Lower Lebennin': 'area:Lebennin:Lower Lebennin',
    'area:Eastern Gondor:Upper Lebennin': 'area:Lebennin:Upper Lebennin',
    'area:Far Anórien:Beacon Hills': 'area:Anórien:Beacon Hills',
    'area:Far Anórien:Taur Drúadan': 'area:Anórien:Taur Drúadan',
    "area:King's Gondor:Blackroot Vale":
        "area:Western Gondor:Blackroot Vale (King's Gondor)",
    "area:King's Gondor:Dor-en-Ernil":
        "area:Belfalas & Dor-en-Ernil:Dor-en-Ernil (King's Gondor)",
    "area:King's Gondor:Lamedon":
        "area:Western Gondor:Lamedon (King's Gondor)",
    "area:King's Gondor:Lower Lebennin":
        "area:Lebennin:Lower Lebennin (King's Gondor)",
    "area:King's Gondor:The Havens of Belfalas":
        "area:Belfalas & Dor-en-Ernil:The Havens of Belfalas (King's Gondor)",
    "area:King's Gondor:Upper Lebennin":
        "area:Lebennin:Upper Lebennin (King's Gondor)",
    'area:Old Anórien:Talath Anor': 'area:Anórien:Talath Anor',
    'area:Wildermore:Balewood': 'area:Fangorn:Balewood',
    'area:Wildermore:Fallows': 'area:Wildermore:The Fallows',
    'area:The Vales of Anduin:Beorning-lands':
        'area:The Vales of Anduin:Beorninglands',
    'area:Imlad Morgul:Rath Dúath': 'area:Imlad Morgul:Rath Duath',
    'area:Umbar-môkh:Dil-irmíz, the Berths':
        'area:Umbar-môkh:Dil-irmíz, The Berths',
    'area:Umbar-môkh:Ilmabiri, the Wells':
        'area:Umbar-môkh:Ilmabiri, The Wells',
    'area:Umbar-môkh:Kamrabezûr, the Vaults':
        'area:Umbar-môkh:Kamrabezûr, The Vaults',
    'area:Umbar-môkh:Khabârkhad, the Crypts':
        'area:Umbar-môkh:Khabârkhad, The Crypts',
    'area:Umbar-môkh:Tâkhdar, the Cellars':
        'area:Umbar-môkh:Tâkhdar, The Cellars',
}


class AreaMigrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CATALOGUE.is_file() or not AREAS_JSON.is_file():
            raise unittest.SkipTest('area migration build not present: %s' % BUILD)
        cls.catalogue = json.loads(CATALOGUE.read_text(encoding='utf-8'))
        cls.areas = json.loads(AREAS_JSON.read_text(encoding='utf-8'))
        cls.tree = {entry['key']: entry for entry in cls.catalogue['area_tree']}
        cls.entries = {kind: cls.catalogue[kind]['en']
                       for kind in ('quests', 'deeds')}

    def test_schema_and_aliases(self):
        self.assertEqual(self.catalogue['schema'], 3)
        self.assertEqual(self.catalogue['builder_schema'], 4)
        self.assertEqual(self.areas['schema'], 1)
        self.assertEqual(self.areas['kind'], 'areas')
        self.assertEqual(self.catalogue['area_aliases'], EXPECTED_ALIASES)
        self.assertEqual(area_model.LEGACY_AREA_ALIASES, EXPECTED_ALIASES)
        self.assertEqual(len(self.catalogue['area_aliases']), 21)
        self.assertTrue(all(old not in self.tree
                            for old in self.catalogue['area_aliases']))
        self.assertTrue(all(new in self.tree
                            for new in self.catalogue['area_aliases'].values()))
        self.assertEqual(self.areas['count'], 679)

    def test_tree_keeps_eight_regions_and_78_zones(self):
        regions = [key for key in self.tree if key.startswith('region:')]
        zones = [key for key in self.tree if key.startswith('zone:')]
        areas = [key for key in self.tree if key.startswith('area:')]
        self.assertEqual(len(regions), 8)
        self.assertEqual(len(zones), 78)
        self.assertEqual(len(areas), 638)
        self.assertEqual(len(self.tree), 724)
        self.assertNotIn('zone:Hithaeglir', self.tree)
        self.assertNotIn('zone:Rohan - Wildermore', self.tree)
        self.assertEqual(set(regions), {
            'region:Eriador', 'region:Rhovanion', 'region:Rohan', 'region:Gondor',
            'region:Mordor', 'region:Tales of Yore', 'region:Haradwaith',
            'region:Rhûn'})
        # 638 area nodes = 602 visible client areas + 8 hidden client nodes
        # + 28 existing special names (34 minus 6 reconciled client spellings).
        self.assertEqual(sum(1 for key in areas
                             if 'client_ids' in self.tree[key] and
                             not self.tree[key].get('hidden')), 602)
        self.assertEqual(sum(1 for key in areas
                             if 'client_ids' in self.tree[key] and
                             self.tree[key].get('hidden')), 8)
        self.assertEqual(sum(1 for key in areas
                             if 'client_ids' not in self.tree[key]), 28)

    def test_tree_parents_are_complete_and_no_duplicate_labels_per_zone(self):
        zones_by_region = Counter()
        labels_by_zone = {}
        for key, node in self.tree.items():
            parent = node.get('parent')
            if key.startswith('region:'):
                self.assertIsNone(parent, key)
            elif key.startswith('zone:'):
                self.assertIn(parent, {k for k in self.tree
                                       if k.startswith('region:')}, key)
                zones_by_region[parent] += 1
            elif key.startswith('area:'):
                self.assertIn(parent, {k for k in self.tree
                                       if k.startswith('zone:')}, key)
                self.assertEqual(labels_by_zone.setdefault(
                    parent, Counter())[node['labels']['en']], 0, key)
                labels_by_zone[parent][node['labels']['en']] += 1
                # every area sits below its key's zone (including colon zones)
                self.assertTrue(key.startswith('area:' + parent[5:] + ':'), key)
        self.assertEqual(sum(zones_by_region.values()), 78)
        self.assertEqual(len(zones_by_region), 8)

    def test_legacy_keys_are_gone_from_paths_and_edges(self):
        old_keys = set(EXPECTED_ALIASES)
        for kind, rows in self.entries.items():
            for row in rows:
                for part in row['path']:
                    self.assertNotIn(part['key'], old_keys, row['id'])
                    if part['key'].startswith(('region:', 'zone:', 'area:')):
                        self.assertIn(part['key'], self.tree, row['id'])
                for field in ('regions', 'zones', 'areas'):
                    for key in row.get(field) or []:
                        self.assertNotIn(key, old_keys, row['id'])
                        self.assertIn(key, self.tree, row['id'])
                path_keys = [part['key'] for part in row['path']]
                for index, key in enumerate(path_keys):
                    if key.startswith('area:'):
                        self.assertEqual(self.tree[key]['parent'],
                                         path_keys[index - 1], row['id'])
                    elif key.startswith('zone:'):
                        self.assertEqual(self.tree[key]['parent'],
                                         path_keys[index - 1], row['id'])
                for key in row.get('areas') or []:
                    parent = self.tree[key]['parent']
                    if parent.startswith('zone:'):
                        self.assertIn(parent, row.get('zones') or [], row['id'])
        edges_path = BUILD / 'edges-en.json'
        if edges_path.is_file():
            edges = json.loads(edges_path.read_text(encoding='utf-8'))['edges']
            located = [edge for edge in edges if edge['kind'] == 'located_in']
            self.assertTrue(located)
            self.assertFalse({edge['to']['id'] for edge in located} & old_keys)
            self.assertTrue(all(edge['to']['id'] in self.tree for edge in located))

    def test_migration_examples(self):
        # A King's Gondor category follows its client area to the real zone
        # and picks the client's (King's Gondor) variant.
        quests = {row['id']: row for row in self.entries['quests']}
        row = quests['70041356']  # A Brother's Word, Central Gondor: Dor-en-Ernil
        self.assertEqual(row['zones'], ['zone:Belfalas & Dor-en-Ernil'])
        self.assertEqual(row['areas'],
                         ['area:Belfalas & Dor-en-Ernil:Dor-en-Ernil'])
        row = quests['70066612']  # The Lord's Edict, King's Gondor: Blackroot Vale
        self.assertEqual(row['zones'], ['zone:Western Gondor'])
        self.assertEqual(row['areas'],
                         ["area:Western Gondor:Blackroot Vale (King's Gondor)"])
        row = quests['70034A72']  # Desperate Refuge, Wildermore: Balewood
        self.assertEqual(row['zones'], ['zone:Fangorn'])
        self.assertEqual(row['areas'], ['area:Fangorn:Balewood'])
        row = quests['7003466A']  # Farms of the Fallows
        self.assertEqual(row['areas'], ['area:Wildermore:The Fallows'])
        # Special multi-zone client areas are present under every client zone.
        for name, zones in (
                ('Edoras', {'Eastfold', 'Rohan - Westemnet'}),
                ('Rhosgobel', {'Mirkwood', 'The Vales of Anduin'}),
                ('Torech Ungol', {'Mordor', 'Imlad Morgul'}),
                ('Dagorlad', {'The Wastes', 'Anórien (After Battle)'}),
                ('Emyn Duir', {'Mordor', 'Mordor Besieged'}),
                ('Cirith Ungol', {'Imlad Morgul', 'Mordor', 'Old Anórien'}),
                ('Minas Tirith', {'Anórien', 'Far Anórien', 'Old Anórien'})):
            found = {node['parent'][5:] for node in self.tree.values()
                     if node['key'].startswith('area:') and
                     node['labels']['en'] == name}
            self.assertEqual(found, zones, name)
        # The self-named client areas are zone nodes, not area keys.
        self.assertIn('client_ids', self.tree['zone:Erebor'])
        self.assertNotIn('area:Erebor:Erebor', self.tree)
        # Azanulbizar moved from the wrong parent to the real colon zone.
        orphan_key = 'area:Tales of Yore: Azanulbizar:Azanulbizar, T.A. 2790'
        self.assertEqual(self.tree[orphan_key]['parent'],
                         'zone:Tales of Yore: Azanulbizar')

    def test_areas_stage_is_wired_into_all(self):
        stages = list(catalogue_all.STAGES)
        self.assertLess(stages.index('catalogue'), stages.index('areas'))
        self.assertLess(stages.index('areas'), stages.index('mob-targets'))
        args = catalogue_all.stage_args('areas', Path('/out'), {
            'data': Path('/daten'), 'export': Path('/daten/full-dat-2026-01-02')})
        self.assertEqual(args[args.index('--catalogue') + 1], '/out/catalogue.json')
        self.assertEqual(args[args.index('--output') + 1], '/out/areas.json')
        self.assertEqual(args[args.index('--export') + 1],
                         '/daten/full-dat-2026-01-02')


if __name__ == '__main__':
    unittest.main()
