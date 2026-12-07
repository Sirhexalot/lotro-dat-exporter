import unittest

from llb.catalogue.format import _unique_edges, entry_to_json
from llb.catalogue.requirements import extract
from llb.catalogue.races import build as build_races, localized_name


class RequirementsTest(unittest.TestCase):
    def test_extracts_supported_conditions_from_client_blob_shapes(self):
        blob = {
            # Values are copied from real DefaultPermissionBlobStruct records.
            'Usage_RequiredFaction': {
                'Usage_RequiredFaction_DataID': 1879091346,
                'Usage_RequiredFaction_Tier': 4,
            },
            'Usage_RequiredRaces': [23],
            'Usage_RequiredCraftProfession': 1879061252,
            'Usage_RequiredCraftProficiency': 3,
            'Usage_RequiredTrait': 1879049557,
            'Usage_RequiredTrait_OrList': [1879101615, 1879338731],
            'Usage_RequiredEffect': 1879205076,
            'Usage_MinGloryRank': 1,
            'Usage_MaxLevel': 50,
            'Usage_WorldEvent_AllConditionList': [
                {'WorldEvent_ConditionValue': 1, 'WorldEvent_Operator': 3,
                 'WorldEvent_WorldEvent': 1879381183},
            ],
            'Usage_WorldEvent_AnyConditionList': [
                {'WorldEvent_ConditionValue': 1, 'WorldEvent_Operator': 3,
                 'WorldEvent_WorldEvent': 1879150963},
                {'WorldEvent_ConditionValue': 2, 'WorldEvent_Operator': 3,
                 'WorldEvent_WorldEvent': 1879150963},
            ],
        }
        rows = extract(blob, {23: '700062A2'})
        by_kind = {}
        for row in rows:
            by_kind.setdefault(row['attributes']['kind'], []).append(row)
        self.assertEqual(set(by_kind), {
            'race', 'faction', 'profession', 'trait', 'effect', 'glory_rank',
            'level_cap', 'world_event',
        })
        self.assertEqual(by_kind['race'][0]['id'], '700062A2')
        self.assertEqual(by_kind['faction'][0]['attributes']['tier'], 4)
        self.assertEqual(by_kind['profession'][0]['attributes']['proficiency'], 3)
        self.assertEqual([row['attributes']['operator'] for row in by_kind['trait']],
                         ['and', 'or', 'or'])
        events = {row['attributes']['operator']: row for row in by_kind['world_event']}
        self.assertEqual(events['and']['attributes']['conditions'], 1)
        self.assertEqual(events['or']['attributes']['conditions'], 2)

    def test_missing_values_do_not_create_requirements(self):
        self.assertEqual(extract({'Usage_RequiredFaction': {'Usage_RequiredFaction_Tier': 4}}), [])
        self.assertEqual(extract({'Usage_RequiredRaces': [23]}), [])

    def test_requires_other_is_a_compatibility_projection(self):
        entry = entry_to_json({'id': '70000001', 'name': 'Example', 'l': '',
                               'p': [], 'vb': 1}, 'quests')
        self.assertIs(entry['requires_other'], True)
        no_other = entry_to_json({'id': '70000002', 'name': 'Example', 'l': '',
                                  'p': []}, 'quests')
        self.assertNotIn('requires_other', no_other)

    def test_deduplicates_same_requirement_edge(self):
        edge = {'from': {'type': 'quest', 'id': '70000001'},
                'to': {'type': 'world_event', 'id': '70000030'},
                'kind': 'requires',
                'attributes': {'kind': 'world_event', 'operator': 'or', 'conditions': 2},
                'source': 'DefaultPermissionBlobStruct'}
        self.assertEqual(_unique_edges([edge, dict(edge)]), [edge])

    def test_world_event_dedupe_keeps_both_operators_and_condition_count(self):
        source = {'type': 'quest', 'id': '70000001'}
        target = {'type': 'world_event', 'id': '70000030'}
        rows = [
            {'from': source, 'to': target, 'kind': 'requires',
             'attributes': {'kind': 'world_event', 'operator': operator,
                            'conditions': count},
             'source': 'DefaultPermissionBlobStruct'}
            for operator, count in (('and', 2), ('or', 3))
        ]
        merged = _unique_edges(rows)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]['attributes']['operator'], ['and', 'or'])
        self.assertEqual(merged[0]['attributes']['conditions'], 5)

    def test_race_exam_phrase_becomes_localized_noun(self):
        self.assertEqual(localized_name({
            'texts': {'de': 'ein Hobbit[n]', 'en': 'a hobbit[n]',
                      'fr': 'un hobbit[n]'}
        }), {'de': 'Hobbit', 'en': 'Hobbit', 'fr': 'Hobbit'})
        self.assertEqual(localized_name({
            'texts': {'de': 'ein Mensch[n]', 'en': 'a Man[n]',
                      'fr': 'un Homme[n]'}
        }), {'de': 'Mensch', 'en': 'Man', 'fr': 'Homme'})
        self.assertEqual(localized_name(None), {'de': None, 'en': None, 'fr': None})

    def test_race_keys_follow_client_code_order(self):
        import json
        import tempfile
        from pathlib import Path

        raw = {'races': {
            '700062A1': {'id': 1879073441, 'code': 81, 'name': {
                'texts': {'de': 'ein Hobbit[n]', 'en': 'a hobbit[n]', 'fr': 'un hobbit[n]'}}},
            '700062A2': {'id': 1879073442, 'code': 23, 'name': None},
            '700062A3': {'id': 1879073443, 'code': 65, 'name': None},
            '700062A4': {'id': 1879073444, 'code': 73, 'name': None},
        }}
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / 'raw.json', Path(folder) / 'races.json'
            source.write_text(json.dumps(raw), encoding='utf-8')
            races = build_races(source, output)['races']
        self.assertEqual(races['700062A1']['key'], 'hobbit')
        self.assertEqual(races['700062A2']['key'], 'man')
        self.assertEqual(races['700062A1']['name']['en'], 'Hobbit')


if __name__ == '__main__':
    unittest.main()
