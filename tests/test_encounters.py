"""Encounter templates: all class-2651/1368 records as one entity.

The unit tests cover the exporter's full read, the structural kinds, the
resolved WorldJoin labels, all linked quest fields, duration/delving/flag
handling, hidden test/prototype markers and the quest-hidden precedence. The
live tests check the 09.12.2026 client split and the overlap with the existing
mission and instance files.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'exporters'))
from exporters.export_encounters import build as build_raw  # noqa: E402
from llb.catalogue.encounters import build as build_catalogue  # noqa: E402

DATA = Path.home() / 'Developer/Lotro/lotro-data'
CACHE = Path.home() / '.cache' / 'llb-catalogue'
RAW = DATA / 'encounters-raw.json'
MISSIONS = DATA / 'missions-raw.json'
FINDER = DATA / 'instance-finder.json'
CATALOGUE = CACHE / 'catalogue.json'
LANGS = ('de', 'en', 'fr')


def texts(name):
    return {'value': name, 'texts': {language: '%s %s' % (name, language)
                                     for language in LANGS}}


def labels(prefix):
    return {language: '%s %s' % (prefix, language) for language in LANGS}


def template(ident, class_index=2651, name='Template', description='Description',
             **properties):
    props = {'PrivateEncounterTemplate_Name': texts(name)}
    if description is not None:
        props['PrivateEncounterTemplate_Description'] = texts(description)
    props.update(properties)
    return {'id': '%08X' % ident, 'class_index': class_index, 'properties': props}


def mission(ident=0x70057E8B, name='Mission: Secrets of the Frostdelf',
            quest=0x70057EBE, hidden_quest=False, **extra):
    props = {
        'PrivateEncounterTemplate_EncounterType': 1,
        'PrivateEncounterTemplate_InstanceQuest': quest,
        'PrivateEncounterTemplate_QuestToBestow_Array': [0x70057EC0],
        'Skirmish_Template_MinLevelScale': 20,
        'Skirmish_Template_MaxLevelScale': 160,
        'PrivateEncounterTemplate_MaxPlayers': 2,
        'Skirmish_Template_GroupSizeArray': [1, 2],
        'Skirmish_Template_DifficultyTierArray': [1],
        'Quest_IsDelvingEligible': 0,
        'PrivateEncounterTemplate_LengthDefault': -1,
        'PrivateEncounterTemplate_ContentLayer': 268436469,
        'PrivateEncounterTemplate_InstanceMilestone': 'ered_mithrin_steel_keep',
    }
    props.update(extra)
    return template(ident, 2651, name=name, **props)


def finder(ident=0x7001A78B, name='Siege of Gondamon'):
    return template(
        ident, 2651, name=name,
        WorldJoin_EncounterType=3, WorldJoin_EncounterCategory=9,
        Skirmish_Template_MinLevelScale=20, Skirmish_Template_MaxLevelScale=160,
        PrivateEncounterTemplate_MaxPlayers=12,
        Skirmish_Template_GroupSizeArray=[1, 2, 3, 6, 12],
        Skirmish_Template_DifficultyTierArray=[1, 2, 3],
        PrivateEncounterTemplate_InstanceQuest=0x7001A76E,
        PrivateEncounterTemplate_QuestToBestow_Array=[0x70029FBD, 0x700523E1],
        PrivateEncounterTemplate_FeaturedInstance_Cap_Quest=0x70029FC0,
        PrivateEncounterTemplate_FeaturedInstance_NonCap_Quest=0x70029FC1,
        PrivateEncounterTemplate_AssociatedQuest_List=[0x70029FC2],
        PrivateEncounterTemplate_RandomBestowalQuests_Array=[{
            'PrivateEncounterTemplate_NumQuestsToBestow': 1,
            'PrivateEncounterTemplate_QuestToBestow_Array': [0x70029FC3, 0x70029FC4]}],
        PrivateEncounterTemplate_EpicQuestInfo={
            'PrivateEncounterTemplate_EpicQuest': 0x70029FC5,
            'PrivateEncounterTemplate_EpicQuestObjective': 3},
        PrivateEncounterTemplate_LengthDefault=23,
        PrivateEncounterTemplate_ContentLayer=268435672,
        PrivateEncounterTemplate_InstanceMilestone='skirmish_gondamon_siege_entrance')


def write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')


class EncounterExportTest(unittest.TestCase):
    def test_raw_keeps_both_classes_and_labels(self):
        rows = [mission(), finder(),
                template(0x70019448, 2651, name='Skirmish: Prototype'),
                template(0x7000040E, 1368, name='Instance: Test'),
                {'id': '70000001', 'class_index': 999, 'properties': {}}]
        enum_labels = {
            'WJEncounterCategory': {'9': labels('Defensive')},
            'WJEncounterType': {'3': labels('Skirmish')},
        }
        raw = build_raw(rows, enum_labels)
        self.assertEqual(raw['count'], 4)
        self.assertEqual(raw['counts'], {'class_2651': 3, 'class_1368': 1})
        self.assertEqual(raw['labels'], enum_labels)
        self.assertIn('7001A78B', raw['records'])
        self.assertIn('7000040E', raw['records'])


class EncounterCatalogueTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        rows = [
            mission(),
            mission(0x70057BDB, name='DNT TEST MISSION', quest=0x70057B00),
            mission(0x70057BDD, name='Instance: Mission Quest Test', quest=0x70057B01),
            mission(0x70057E91, name='Mission: Bare', quest=0x70057B02,
                    Quest_IsDelvingEligible=1, PrivateEncounterTemplate_LengthDefault=45),
            finder(),
            template(0x70019448, 2651, name='Skirmish: Prototype',
                     PrivateEncounterTemplate_InstanceQuest=0x70019449,
                     PrivateEncounterTemplate_ContentLayer=1),
            template(0x700355EA, 2651, name="Helm's Deep Prototype - Render",
                     description='Render Test', WorldJoin_EncounterCategory=0,
                     PrivateEncounterTemplate_ContentLayer=2),
            template(0x7000040E, 1368, name='Instance: Unravelling the Thread',
                     description=None,
                     PrivateEncounterTemplate_InstanceQuest=0x7000040F,
                     PrivateEncounterTemplate_ContentLayer=3),
            template(0x7005A5FB, 1368, name='Instance: DNT',
                     PrivateEncounterTemplate_ContentLayer=4),
            template(0x7002C452, 1368, name='Muckle: Moria',
                     WorldJoin_EncounterType=6,
                     Skirmish_Template_GroupSizeArray=[6],
                     PrivateEncounterTemplate_MaxPlayers=12,
                     Skirmish_Template_DifficultyTierArray=[1],
                     PrivateEncounterTemplate_ContentLayer=5),
        ]
        enum_labels = {
            'WJEncounterCategory': {'9': labels('Defensive'), '0': labels('Undef')},
            'WJEncounterType': {'3': labels('Skirmish'), '6': labels('Team')},
        }
        self.source = self.root / 'encounters-raw.json'
        write(self.source, build_raw(rows, enum_labels))
        quests = [{'id': '%08X' % 0x70057B01, 'hidden': True,
                   'hidden_reason': 'filtered'}]
        write(self.root / 'catalogue.json', {
            'quests': {language: quests for language in LANGS},
            'area_tree': [],
        })
        self.payload = build_catalogue(self.source, self.root / 'catalogue.json')
        self.rows = self.payload['encounters']

    def tearDown(self):
        self.folder.cleanup()

    def test_kinds_and_counts(self):
        self.assertEqual(self.payload['count'], 10)
        counts = self.payload['counts']
        self.assertEqual((counts['class_2651'], counts['class_1368']), (7, 3))
        self.assertEqual((counts['missions'], counts['finder_instances'],
                          counts['prototypes'], counts['private_instances']),
                         (4, 3, 1, 2))
        self.assertEqual(self.rows['70057E8B']['kind'], 'mission')
        self.assertEqual(self.rows['7001A78B']['kind'], 'finder_instance')
        self.assertEqual(self.rows['70019448']['kind'], 'prototype')
        self.assertEqual(self.rows['7000040E']['kind'], 'private_instance')
        # The category-0 render template is a finder template by its field,
        # hidden because its name is a prototype.
        self.assertEqual(self.rows['700355EA']['kind'], 'finder_instance')
        self.assertEqual(self.rows['700355EA']['cluster_id'], '0')
        self.assertEqual(self.rows['700355EA']['cluster']['en'], 'Undef en')

    def test_mission_fields_and_absent_optional_fields(self):
        row = self.rows['70057E8B']
        self.assertEqual(row['name']['en'], 'Mission: Secrets of the Frostdelf en')
        self.assertEqual(row['description']['de'], 'Description de')
        self.assertEqual(row['encounter_type'], 1)
        self.assertEqual(row['levels'], [20, 160])
        self.assertEqual(row['group_sizes'], [1, 2])
        self.assertEqual(row['max_players'], 2)
        self.assertEqual(row['difficulty_tiers'], [1])
        self.assertEqual(row['quest'], '70057EBE')
        self.assertEqual(row['quests'], ['70057EC0'])
        self.assertIs(row['delving_eligible'], False)
        # LengthDefault -1 is not a duration.
        self.assertNotIn('duration_minutes', row)
        self.assertEqual(row['content_layer'], 268436469)
        self.assertEqual(row['milestone'], 'ered_mithrin_steel_keep')
        bare = self.rows['70057E91']
        self.assertEqual(bare['duration_minutes'], 45)
        self.assertIs(bare['delving_eligible'], True)

    def test_worldjoin_labels_and_linked_quests(self):
        row = self.rows['7001A78B']
        self.assertEqual((row['type'], row['cluster_id']), (3, '9'))
        self.assertEqual(row['type_label']['de'], 'Skirmish de')
        self.assertEqual(row['cluster']['fr'], 'Defensive fr')
        self.assertEqual(row['quest'], '7001A76E')
        self.assertEqual(row['quests'], ['70029FBD', '700523E1'])
        self.assertEqual(row['featured_instance'], {
            'cap_quest': '70029FC0', 'non_cap_quest': '70029FC1'})
        self.assertEqual(row['associated_quests'], ['70029FC2'])
        self.assertEqual(row['random_bestowal_quests'], [
            {'count': 1, 'quests': ['70029FC3', '70029FC4']}])
        self.assertEqual(row['epic_quest'], {
            'quest': '70029FC5', 'objective': 3})
        self.assertEqual(row['duration_minutes'], 23)
        self.assertNotIn('delving_eligible', row)

    def test_private_instance_without_description(self):
        row = self.rows['7000040E']
        self.assertNotIn('description', row)
        self.assertEqual(row['quest'], '7000040F')
        muckle = self.rows['7002C452']
        self.assertEqual(muckle['type_label']['en'], 'Team en')
        self.assertNotIn('cluster_id', muckle)
        self.assertNotIn('levels', muckle)

    def test_hidden_test_entries_and_quest_precedence(self):
        self.assertIs(self.rows['70057BDB']['hidden'], True)
        self.assertEqual(self.rows['70057BDB']['hidden_reason'], 'test')
        # A hidden catalogue quest wins over the name marker, as in missions.
        self.assertEqual(self.rows['70057BDD']['hidden_reason'], 'filtered')
        self.assertEqual(self.rows['70019448']['hidden_reason'], 'prototype')
        self.assertEqual(self.rows['700355EA']['hidden_reason'], 'prototype')
        self.assertEqual(self.rows['7005A5FB']['hidden_reason'], 'test')
        for ident in ('70057E8B', '7001A78B', '7000040E', '7002C452'):
            self.assertNotIn('hidden', self.rows[ident])
        self.assertEqual(self.payload['counts']['hidden'], 5)


class EncounterLiveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not RAW.is_file():
            raise unittest.SkipTest('encounters-raw.json not exported')
        cls.payload = build_catalogue(RAW, CATALOGUE if CATALOGUE.is_file() else None)
        cls.rows = cls.payload['encounters']

    def test_all_1579_client_templates(self):
        counts = self.payload['counts']
        self.assertEqual(self.payload['count'], 1579)
        self.assertEqual((counts['class_2651'], counts['class_1368']), (586, 993))
        self.assertEqual((counts['missions'], counts['finder_instances'],
                          counts['prototypes'], counts['private_instances']),
                         (415, 173, 1, 990))
        self.assertEqual(counts['with_name'], 1579)
        self.assertEqual(counts['with_description'], 1575)
        self.assertEqual(counts['with_duration'], 148)
        self.assertEqual(counts['with_delving_eligible'], 414)
        self.assertEqual(counts['delving_eligible'], 231)
        self.assertEqual(counts['with_quest'], 1277)
        self.assertEqual(counts['with_quests'], 205)
        self.assertEqual(counts['with_type'], 172)
        self.assertEqual(counts['with_cluster'], 169)

    def test_hidden_tests_and_prototype_are_marked(self):
        marked = {ident: row['hidden_reason'] for ident, row in self.rows.items()
                  if row.get('hidden')}
        for ident in ('70057BDB', '7002ADEC', '7005A5FB', '70069825', '7006EB9A',
                      '7000724F'):
            self.assertEqual(marked.get(ident), 'test', ident)
        self.assertEqual(marked.get('700355EA'), 'prototype')
        self.assertIn('70057BDD', marked)

    def test_mission_and_instance_ids_are_contained(self):
        if MISSIONS.is_file():
            missions = json.loads(MISSIONS.read_text(encoding='utf-8'))['missions']
            self.assertEqual(set(missions) - set(self.rows), set())
            for ident in missions:
                self.assertEqual(self.rows[ident]['kind'], 'mission')
        if FINDER.is_file():
            finder = json.loads(FINDER.read_text(encoding='utf-8'))['instances']
            for entry in finder:
                self.assertIn(entry['id'], self.rows)
                self.assertEqual(self.rows[entry['id']]['kind'], 'finder_instance')

    def test_worldjoin_labels_are_resolved(self):
        row = self.rows['7001A78B']
        self.assertEqual(row['cluster_id'], '9')
        self.assertEqual(row['cluster']['en'], 'Defensive')
        self.assertEqual(row['type'], 3)
        self.assertEqual(row['type_label']['en'], 'Skirmish')
        muckle = self.rows['7002C452']
        self.assertNotIn('cluster_id', muckle)
        self.assertEqual(muckle['type_label']['en'], 'Team')


if __name__ == '__main__':
    unittest.main()
