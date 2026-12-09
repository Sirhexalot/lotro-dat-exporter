"""NPC directory: services, quest roles, placements and non-NPC bestowers."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from llb.catalogue.npcs import build


def text(value_de, value_en=None):
    return {'value': value_en or value_de,
            'texts': {'de': value_de, 'en': value_en or value_de,
                      'fr': value_en or value_de}}


class NpcBuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.b, cls.bestower = '70000001', '70000002', '70000009'
        raw = {'npcs': {
            cls.a: {
                'id': cls.a, 'class_index': 1724,
                'name': text('Karlo Schwarzhain[mn]', 'Carlo Blagrove[mn]'),
                'title': text('Gastwirt[mn]', 'Tavern Keep[m]'),
                'greeting': text("'Willkommen!'", "'Welcome!'"),
                'gender': 'MALE',
                'active_quests': [
                    {'quest': 1, 'role': 'bestow1'}, {'quest': 3, 'role': 'bestow2'},
                    {'quest': 2, 'role': 'npctalk1'}, {'quest': 3, 'role': 'npccomment2'},
                    {'quest': 2, 'role': 'npccomment2'},
                ],
                'vendor_items': [10, 11], 'barter': True, 'trainer_class': 162,
                'banker': True, 'account_banker': True, 'wardrobe': True,
                'stable_master': True,
            },
            cls.b: {'id': cls.b, 'class_index': 1724,
                    'name': text('Wache'), 'active_quests': [], 'vendor_items': []},
        }}
        base = {'region': 1, 'instance': 0, 'cell': '00000000', 'block_x': 10,
                'block_y': 20, 'block_z': 0, 'local_x': 1.5, 'local_y': 2.5,
                'local_z': 3.5, 'latitude': -30.5, 'longitude': -40.5}
        positions = [dict(base, did=cls.a, layer=0), dict(base, did=cls.a, layer=5),
                     dict(base, did=cls.b, layer=0), dict(base, did=cls.bestower, layer=0)]
        blocks = {'regions': {'1': {'10,20': 111}}}
        givers = {'givers': {
            cls.a: {'name': {'de': 'Karlo', 'en': 'Carlo', 'fr': 'Carlo'}, 'class': 1724},
            cls.bestower: {'name': {'de': 'Anschlagtafel', 'en': 'Notice Board',
                                    'fr': 'Panneau d’affichage'},
                           'class': 796, 'title': text('Tafel'), 'gender': None},
            '70000008': {'name': {}, 'class': 796},
        }}
        classes = {'classes': [{'code': 162, 'name': {'de': 'Jäger', 'en': 'Hunter',
                                                       'fr': 'Chasseur'}}]}
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name, payload in (('raw.json', raw), ('blocks.json', blocks),
                                  ('givers.json', givers), ('classes.json', classes)):
                (root / name).write_text(json.dumps(payload), encoding='utf-8')
            (root / 'positions.jsonl').write_text(
                '\n'.join(map(json.dumps, positions)), encoding='utf-8')
            cls.output = root / 'npcs.json'
            cls.result = build(root / 'raw.json', root / 'positions.jsonl',
                               root / 'blocks.json', cls.output, root / 'givers.json',
                               root / 'classes.json')
            cls.written = json.loads(cls.output.read_text(encoding='utf-8'))
        cls.entries = cls.result['npcs']

    def test_roles_come_from_the_client_flags(self):
        entry = self.entries[self.a]
        self.assertEqual(entry['roles'], ['quest_giver', 'vendor', 'barterer',
                                          'stable_master', 'vault', 'shared_storage',
                                          'wardrobe', 'trainer'])
        self.assertEqual(entry['trainer'],
                         {'code': 162, 'name': {'de': 'Jäger', 'en': 'Hunter',
                                                'fr': 'Chasseur'}})

    def test_giving_a_quest_wins_over_taking_part(self):
        entry = self.entries[self.a]
        self.assertEqual(entry['gives'], [1, 3])
        self.assertEqual(entry['part_of'], [2])

    def test_names_and_titles_lose_the_export_markup(self):
        entry = self.entries[self.a]
        self.assertEqual(entry['name'], {'de': 'Karlo Schwarzhain', 'en': 'Carlo Blagrove',
                                         'fr': 'Carlo Blagrove'})
        self.assertEqual(entry['title']['en'], 'Tavern Keep')
        self.assertEqual(entry['greeting']['en'], "'Welcome!'")

    def test_an_npc_without_a_service_keeps_no_role_list(self):
        self.assertNotIn('roles', self.entries[self.b])
        self.assertEqual(self.entries[self.b]['positions'], [
            {'region': 1, 'instance': 0, 'cell': '00000000', 'block_x': 10,
             'block_y': 20, 'block_z': 0, 'local_x': 1.5, 'local_y': 2.5,
             'local_z': 3.5, 'latitude': -30.5, 'longitude': -40.5,
             'layer': 0, 'area_id': 111}])

    def test_positions_keep_their_content_layer(self):
        layers = [point['layer'] for point in self.entries[self.a]['positions']]
        self.assertEqual(layers, [0, 5])

    def test_a_bestower_that_is_not_an_npc_stays_in_the_directory(self):
        entry = self.entries[self.bestower]
        self.assertEqual(entry['class'], 796)
        self.assertTrue(entry['bestower'])
        self.assertEqual(entry['roles'], ['quest_giver'])
        self.assertEqual(entry['name']['en'], 'Notice Board')
        self.assertEqual(len(entry['positions']), 1)
        self.assertNotIn('70000008', self.entries)

    def test_counts_state_what_the_entries_hold(self):
        self.assertEqual(self.result['count'], 3)
        self.assertEqual(self.result['counts']['npcs'], 2)
        self.assertEqual(self.result['counts']['bestowers_not_npc'], 1)
        self.assertEqual(self.result['counts']['quest_givers'], 2)
        self.assertEqual(self.result['counts']['positions'], 4)
        self.assertEqual(self.result['counts']['layered_positions'], 1)
        self.assertEqual(json.loads(json.dumps(self.result)), self.written)


if __name__ == '__main__':
    unittest.main()
