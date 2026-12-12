"""Warbands: one row per leader, and no row for anything else."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from llb.catalogue.warbands import build

LANGS = ('en', 'de', 'fr')
PREFIX = {'en': 'Warband', 'de': 'Kampfgruppe', 'fr': 'Troupe de guerre'}

LEADER = 0x70030F68
QUEST = '70030F81'
NORMAL_LEADER = 0x7002CB7C
NORMAL_QUEST = '7003AAAA'


def texts(prefix, name):
    return {'value': '%s: %s' % (prefix, name),
            'texts': {language: '%s: %s' % (PREFIX[language], name)
                      for language in LANGS}}


def properties(level=79, category=155, full=True):
    result = {'Quest_Category': category, 'Quest_ChallengeLevel': level,
              'Quest_MaxTimesCompletable': -1}
    if full:
        result.update({
            'Quest_IsRaidQuest': 1,
            'Quest_IsDailyGlobalReset': 1,
            'Quest_IsSmallFellowshipRecommended': 1,
            'Quest_SecondsUntilRetry': 3600,
            'Quest_PositiveFaction': {'Quest_FactionDID': 0x7002E2B8,
                                      'Quest_RepTier': 4},
            'Quest_QuestTreasureDID': 0x7001C2CD,
        })
    return result


def objectives(did):
    return [{'Quest_CompletionConditionArray': [[
        {'QuestEvent_EventOrder': 0, 'QuestEvent_ID': 56,
         'QuestEvent_MonsterDID': did, 'QuestEvent_Number': 1}]]}]


def warband_quest(ident, name='Dahámab', full=True):
    return {'id': ident, 'class_index': 1398,
            'title': texts('Warband', name),
            'description': {'value': 'A warband roams.', 'texts': {
                language: 'A warband roams.' for language in LANGS}},
            'objectives': objectives(LEADER),
            'properties': properties(full=full)}


def deed(ident, quest_ident, title='Warbands: Norcrofts'):
    return {'id': ident, 'class_index': 1398,
            'title': {'value': title, 'texts': {
                'en': title, 'de': 'Kampfgruppen: Norhofen',
                'fr': 'Troupes de guerre : Norcrofts'}},
            'objectives': [{'Quest_CompletionConditionArray': [[
                {'QuestEvent_ID': 32, 'QuestEvent_QuestComplete': int(quest_ident, 16)}
            ]]}],
            'properties': {}}


def mob(name='Dahámab', places=True):
    entry = {'id': LEADER, 'name': {language: name for language in LANGS},
             'genus': [1], 'species': 6, 'alignment': 3, 'class': 212,
             'class_filter': 2, 'division': 321}
    if places:
        entry['places'] = [{'layer': 0, 'region': 2, 'block_x': 100,
                            'block_y': 100, 'longitude': -51.5,
                            'latitude': -38.5, 'area_id': 5}]
    return entry


class WarbandBuildTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        (self.root / 'quests.json').write_text(json.dumps([
            warband_quest(QUEST),
            # A normal quest that also kills a creature.
            {'id': NORMAL_QUEST, 'class_index': 1398,
             'title': {'value': 'Hunters in the Blinding White',
                       'texts': {language: 'Hunters in the Blinding White'
                                 for language in LANGS}},
             'objectives': objectives(NORMAL_LEADER),
             'properties': properties(level=85, full=False)},
        ]), encoding='utf-8')
        (self.root / 'deeds.json').write_text(json.dumps([
            deed('700361C1', QUEST)]), encoding='utf-8')
        (self.root / 'catalogue.json').write_text(json.dumps({
            'quests': {language: [{'id': QUEST, 'name': 'Warband: Dahámab',
                                   'level': 79, 'min_level': 78,
                                   'path': [{'key': 'region:Rohan', 'label': 'Rohan'},
                                            {'key': 'zone:Croftlands', 'label': 'Croftlands'},
                                            {'key': 'area:Croftlands:Norcrofts',
                                             'label': 'Norcrofts'}]}]
                       for language in LANGS},
            'area_tree': [{'key': 'region:Rohan', 'labels': {'en': 'Rohan'}},
                          {'key': 'zone:Croftlands', 'labels': {'en': 'Croftlands'}},
                          {'key': 'area:Croftlands:Norcrofts',
                           'labels': {language: 'Norcrofts' for language in LANGS}}],
        }), encoding='utf-8')
        (self.root / 'mobs.json').write_text(json.dumps({'mobs': {
            '70030F68': mob()}}), encoding='utf-8')
        (self.root / 'rewards.json').write_text(json.dumps({
            'tables': {'7001C2CD': {'fixed': [['70000411', 2]],
                                    'choice': [['70000412', 1]]}},
        }), encoding='utf-8')
        (self.root / 'items.json').write_text(json.dumps({'items': {
            '70000411': {'name': {language: 'Hengaim' for language in LANGS}},
            '70000412': {'name': {language: 'Cloak of Cardolan' for language in LANGS}},
        }}), encoding='utf-8')
        (self.root / 'factions.json').write_text(json.dumps({'factions': [
            {'id': '7002E2B8', 'name': {language: 'Men of the Norcrofts'
                                       for language in LANGS}}]}), encoding='utf-8')
        self.output = self.root / 'warbands.json'
        self.data = build(self.root, self.root / 'catalogue.json',
                          self.root / 'mobs.json', self.output,
                          self.root / 'rewards.json', self.root / 'items.json',
                          self.root / 'factions.json')

    def tearDown(self):
        self.folder.cleanup()

    def test_a_warband_with_all_fields(self):
        self.assertEqual(self.data['count'], 1)
        row = self.data['warbands']['70030F68']
        self.assertEqual(row['creature'], LEADER)
        self.assertEqual(row['quests'], [QUEST])
        self.assertEqual(row['deeds'], ['700361C1'])
        self.assertEqual(row['level'], 79)
        self.assertEqual(row['area']['key'], 'area:Croftlands:Norcrofts')
        self.assertEqual(row['name']['de'], 'Dahámab')
        self.assertEqual(row['title']['en'], 'Warband: Dahámab')
        self.assertEqual(row['group'], {'raid': True, 'small_fellowship': True})
        self.assertTrue(row['repeatable'])
        self.assertTrue(row['daily_reset'])
        self.assertEqual(row['retry_seconds'], 3600)
        self.assertEqual(row['min_level'], 78)
        self.assertEqual(row['reputation']['name']['en'], 'Men of the Norcrofts')
        self.assertEqual(row['reputation']['tier'], 4)
        self.assertEqual(row['loot']['treasure'], '7001C2CD')
        self.assertEqual([entry['item'] for entry in row['loot']['rows']],
                         ['70000411', '70000412'])
        self.assertEqual(row['loot']['rows'][0]['count'], 2)
        self.assertEqual(row['loot']['rows'][1]['choice'], True)
        self.assertEqual(row['loot']['rows'][0]['name']['de'], 'Hengaim')
        self.assertEqual(len(row['places']), 1)
        # the written file says the same
        written = json.loads(self.output.read_text(encoding='utf-8'))
        self.assertEqual(written['counts']['warbands'], 1)
        self.assertEqual(written['counts']['also_in_mobs'], 1)

    def test_warband_without_optional_fields_keeps_them_absent(self):
        # A warband whose quest states only the name and the leader.
        (self.root / 'quests.json').write_text(json.dumps([
            {'id': QUEST, 'class_index': 1398,
             'title': texts('Warband', 'Dahámab'),
             'objectives': objectives(LEADER),
             'properties': {'Quest_Category': 155}}]), encoding='utf-8')
        (self.root / 'deeds.json').write_text('[]', encoding='utf-8')
        (self.root / 'mobs.json').write_text(json.dumps({'mobs': {
            '70030F68': {'id': LEADER, 'name': {language: 'Dahámab'
                                                for language in LANGS}}}}),
            encoding='utf-8')
        (self.root / 'catalogue.json').write_text(json.dumps({'quests': {}}),
                                                  encoding='utf-8')
        data = build(self.root, self.root / 'catalogue.json',
                     self.root / 'mobs.json', None)
        row = data['warbands']['70030F68']
        for field in ('description', 'level', 'path', 'area', 'places', 'deeds',
                      'group', 'repeatable', 'daily_reset', 'retry_seconds',
                      'min_level', 'reputation', 'loot'):
            self.assertNotIn(field, row, field)
        self.assertEqual(data['counts']['without_name_de'], 0)

    def test_a_normal_mob_is_no_warband(self):
        # The leader of the ordinary quest is a mob in mobs.json, not a warband.
        self.assertNotIn('7002CB7C', self.data['warbands'])
        self.assertEqual([row['creature'] for row in self.data['warbands'].values()],
                         [LEADER])
        # a warband-named quest without a creature objective is skipped
        (self.root / 'quests.json').write_text(json.dumps([
            {'id': QUEST, 'class_index': 1398,
             'title': texts('Warband', 'Dahámab'),
             'objectives': [], 'properties': {}}]), encoding='utf-8')
        data = build(self.root, self.root / 'catalogue.json',
                     self.root / 'mobs.json', None)
        self.assertEqual(data['count'], 0)
        self.assertEqual(data['counts']['skipped_without_leader'], 1)

    def test_warband_two_shares_the_leader_row(self):
        second = warband_quest('70035A7D', name='Gîmtog')
        second['title'] = {'value': 'Warband II: Gîmtog',
                           'texts': {language: '%s II: Gîmtog' % PREFIX[language]
                                     for language in LANGS}}
        second['properties']['Quest_SecondsUntilRetry'] = 600
        second['properties'].pop('Quest_IsDailyGlobalReset')
        (self.root / 'quests.json').write_text(json.dumps([
            warband_quest(QUEST, name='Gîmtog'), second]), encoding='utf-8')
        data = build(self.root, self.root / 'catalogue.json',
                     self.root / 'mobs.json', None)
        row = data['warbands']['70030F68']
        self.assertEqual(row['quests'], [QUEST, '70035A7D'])
        self.assertEqual(row['title']['en'], 'Warband: Gîmtog')
        # The reset the second quest states is part of the same warband.
        self.assertEqual(row['retry_seconds'], 600)
        self.assertTrue(row['daily_reset'])
        self.assertEqual(data['count'], 1)
        self.assertEqual(data['counts']['quests'], 2)


if __name__ == '__main__':
    unittest.main()
