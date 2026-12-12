"""Missions: the class-2651 split and the written catalogue row."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'exporters'))
sys.path.insert(0, str(ROOT))
from exporters.export_missions import build as build_raw
from llb.catalogue.missions import build as build_catalogue

LANGS = ('en', 'de', 'fr')
QUEST = '70057EBE'
ITEM = '70058319'


def texts(prefix):
    return {'value': prefix, 'texts': {lang: '%s %s' % (prefix, lang) for lang in LANGS}}


def mission(ident, name='Mission: Secrets of the Frostdelf', full=True,
            encounter_type=1, quest=QUEST):
    properties = {
        'PrivateEncounterTemplate_EncounterType': encounter_type,
        'PrivateEncounterTemplate_Name': texts(name),
    }
    if full:
        properties.update({
            'PrivateEncounterTemplate_Description': texts('Within the halls'),
            'PrivateEncounterTemplate_InstanceQuest': int(quest, 16),
            'Skirmish_Template_MinLevelScale': 20,
            'Skirmish_Template_MaxLevelScale': 160,
            'PrivateEncounterTemplate_MaxPlayers': 2,
            'Skirmish_Template_GroupSizeArray': [1, 2],
            'Skirmish_Template_DifficultyTierArray': [1],
            'Quest_IsDelvingEligible': 1,
            'PrivateEncounterTemplate_InstanceMilestone': 'ered_mithrin_steel_keep',
        })
    return {'id': '%08X' % ident, 'class_index': 2651, 'properties': properties}


def instance(ident):
    return {'id': '%08X' % ident, 'class_index': 2651, 'properties': {
        'PrivateEncounterTemplate_Name': texts('Ost Elendil'),
        'WorldJoin_EncounterType': 4,
        'WorldJoin_EncounterCategory': 6,
        'PrivateEncounterTemplate_PaperItemAwardArray': [],
    }}


def template_1368(ident):
    return {'id': '%08X' % ident, 'class_index': 1368, 'properties': {
        'PrivateEncounterTemplate_Name': texts('A skirmish'),
    }}


class MissionExportTest(unittest.TestCase):
    def test_only_encounter_type_one_is_a_mission(self):
        rows = [mission(0x70057E8B), mission(0x70057BDD, name='Instance: Mission Quest Test'),
                instance(0x7002148C), template_1368(0x70000010)]
        raw = build_raw(rows)
        self.assertEqual(sorted(raw['missions']), ['70057BDD', '70057E8B'])
        self.assertEqual(raw['counts']['missions'], 2)
        self.assertEqual(raw['counts']['instances'], 1)
        self.assertEqual(raw['counts']['class_1368_ignored'], 1)

    def test_mission_fields_and_name_languages(self):
        raw = build_raw([mission(0x70057E8B)])
        row = raw['missions']['70057E8B']
        self.assertEqual(row['name'], {lang: 'Mission: Secrets of the Frostdelf %s' % lang
                                       for lang in LANGS})
        self.assertEqual(row['quest'], QUEST)
        self.assertEqual((row['level_min'], row['level_max']), (20, 160))
        self.assertEqual(row['group_sizes'], [1, 2])
        self.assertEqual(row['max_players'], 2)
        self.assertTrue(row['delving_eligible'])

    def test_a_name_gap_is_kept_open_not_filled(self):
        row = mission(0x70057E8B)
        row['properties']['PrivateEncounterTemplate_Name']['texts'].pop('fr')
        raw = build_raw([row])
        self.assertEqual(sorted(raw['missions']['70057E8B']['name']), ['de', 'en'])


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding='utf-8')


class MissionCatalogueTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.export = self.root / 'export'
        quest_row = {
            'id': QUEST,
            'name': 'Mission: Die Geheimnisse der Frostgrotte',
            'level': None,
            'path': [{'key': 'region:Rhovanion', 'label': 'Rhovanion'},
                     {'key': 'zone:Gundabad', 'label': 'Gundabad'},
                     {'key': 'category:350', 'label': 'Mission'}],
        }
        unresolved = dict(quest_row, id='70057EBF',
                          path=[{'key': 'region:@missions', 'label': '@missions'},
                                {'key': 'zone:Mission', 'label': 'Mission'},
                                {'key': 'category:350', 'label': 'Mission'}])
        write_json(self.export / 'quests.json', [
            {'id': QUEST, 'class_index': 1398, 'properties': {
                'DefaultPermissionBlobStruct': {'Usage_MinLevel': 50},
                'Quest_MaxTimesCompletable': -1,
                'Quest_IsDailyGlobalReset': 1,
                'Quest_LootTable': [{'Quest_LootItemDID': int(ITEM, 16),
                                     'Quest_LootItemProbability': 100,
                                     'Quest_LootMonsterDID': int('7005830F', 16)}],
            }},
            {'id': '70057EBF', 'class_index': 1398, 'properties': {}},
        ])
        write_json(self.root / 'catalogue.json', {
            'quests': {lang: [quest_row, unresolved] for lang in LANGS},
            'area_tree': [
                {'key': 'region:Rhovanion', 'labels': {'de': 'Rhovanion', 'en': 'Rhovanion',
                                                       'fr': 'Rhovanion'}},
                {'key': 'zone:Gundabad', 'labels': {'de': 'Gundabad', 'en': 'Gundabad',
                                                    'fr': 'Gundabad'}},
            ],
        })
        write_json(self.root / 'items.json', {'items': {ITEM: {
            'name': {'de': 'Schmiedestahl-Griff', 'en': 'Steel-wrought Handle',
                     'fr': 'Poignée en acier'}}}})
        raw = build_raw([mission(0x70057E8B),
                         mission(0x70057E90, name='Mission: Trouble in the Armoury', quest='70057EBF'),
                         mission(0x70057E91, name='Mission: Bare', full=False),
                         instance(0x7002148C)])
        self.source = self.root / 'missions-raw.json'
        write_json(self.source, raw)

    def tearDown(self):
        self.folder.cleanup()

    def build(self):
        return build_catalogue(self.source, self.export, self.root / 'catalogue.json',
                               self.root / 'items.json', self.root / 'factions.json')

    def test_full_mission(self):
        row = self.build()['missions']['70057E8B']
        self.assertEqual(row['quest'], QUEST)
        self.assertEqual(row['path'][1], 'zone:Gundabad')
        self.assertEqual(row['area']['labels']['de'], 'Gundabad')
        self.assertEqual(row['levels'], [20, 160])
        self.assertEqual(row['requires'], {'min_level': 50})
        self.assertTrue(row['repeatable'])
        self.assertTrue(row['daily_reset'])
        self.assertTrue(row['delving_eligible'])
        self.assertEqual(row['loot'][0]['item'], ITEM)
        self.assertEqual(row['loot'][0]['name']['de'], 'Schmiedestahl-Griff')

    def test_unresolved_zone_writes_no_area(self):
        row = self.build()['missions']['70057E90']
        self.assertIn('path', row)
        self.assertNotIn('area', row)

    def test_mission_without_optional_fields_leaves_them_out(self):
        row = self.build()['missions']['70057E91']
        for field in ('description', 'quest', 'path', 'area', 'levels', 'max_players',
                      'group_sizes', 'difficulty_tiers', 'delving_eligible', 'requires',
                      'repeatable', 'daily_reset', 'loot', 'hidden'):
            self.assertNotIn(field, row)
        self.assertNotIn('unknown', json.dumps(row))

    def test_instance_is_not_a_mission(self):
        missions = self.build()['missions']
        self.assertEqual(sorted(missions), ['70057E8B', '70057E90', '70057E91'])
        self.assertNotIn('7002148C', missions)


if __name__ == '__main__':
    unittest.main()
