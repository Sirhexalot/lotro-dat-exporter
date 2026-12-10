"""Creature targets, counted entries and the warband candidate hint."""
import json
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import format as fmt
from llb.catalogue.edges import EDGE_KIND_BY_NAME, ENTITY_BY_KEY

CATALOGUE = Path.home() / '.cache' / 'llb-catalogue'


def _records(quests, deeds):
    return {language: {'quests': list(quests), 'deeds': list(deeds)}
            for language in fmt.LOCALES}


def _edges(folder):
    return json.loads((Path(folder) / 'edges-en.json').read_text(encoding='utf-8'))


class EntityTest(unittest.TestCase):
    def test_mob_is_a_known_entity(self):
        self.assertIn('mob', ENTITY_BY_KEY)
        self.assertEqual(ENTITY_BY_KEY['mob'].identifier, 'eight-digit hex id')

    def test_targets_and_counts_are_direct_objective_edges(self):
        targets = EDGE_KIND_BY_NAME['targets']
        self.assertEqual(targets.source, ('quest', 'deed'))
        self.assertEqual(targets.target, ('mob',))
        self.assertEqual(targets.fields, ('objective',))
        self.assertEqual(targets.artifact, 'edges-<language>.json')
        self.assertIn('QuestEvent_MonsterDID', targets.evidence)

        counts = EDGE_KIND_BY_NAME['counts']
        self.assertEqual(counts.source, ('deed',))
        self.assertEqual(counts.target, ('quest', 'deed'))
        self.assertIn('QuestEvent_QuestComplete', counts.evidence)
        # "counts" is not a prerequisite and must not be merged into it.
        self.assertNotIn('prerequisite', counts.evidence)


class ProjectionTest(unittest.TestCase):
    def test_targets_and_counts_from_one_detail(self):
        records = _records(
            [{'id': '70000001', 'name': 'Warband: A', 'level': 1, 'path': [],
              'warband_candidate': 'Warband'},
             {'id': '70000002', 'name': 'B', 'level': 1, 'path': []}],
            [{'id': '70000003', 'name': 'Warbands: X', 'level': 1, 'path': [],
              'warband_candidate': 'Warbands'},
             {'id': '70000004', 'name': 'Y', 'level': 1, 'path': []}])
        details = {language: {} for language in fmt.LOCALES}
        details['en'] = {
            '70000001': {'monsters': [[1, '70000010']]},
            # A deed counts a quest and another deed; the ids share one space.
            '70000003': {'completes': [[1, '70000001'], [2, '70000004'],
                                       [2, '70000002']]},
        }
        with tempfile.TemporaryDirectory() as folder:
            fmt.write_edges(folder, records, details)
            rows = _edges(folder)['edges']
        targets = [row for row in rows if row['kind'] == 'targets']
        self.assertEqual(targets, [{
            'from': {'type': 'quest', 'id': '70000001'},
            'to': {'type': 'mob', 'id': '70000010'},
            'kind': 'targets',
            'attributes': {'objective': 1},
            'source': 'Quest_CompletionConditionArray/QuestEvent_MonsterDID'}])
        counts = {row['to']['id']: row['to']['type'] for row in rows
                  if row['kind'] == 'counts'}
        self.assertEqual(counts, {'70000001': 'quest', '70000004': 'deed',
                                  '70000002': 'quest'})
        for row in rows:
            if row['kind'] == 'counts':
                self.assertEqual(row['from'], {'type': 'deed', 'id': '70000003'})
                self.assertEqual(
                    row['source'],
                    'Quest_CompletionConditionArray/QuestEvent_QuestComplete')

    def test_duplicate_targets_collapse_to_one_edge(self):
        records = _records([{'id': '70000001', 'name': 'A', 'level': 1,
                             'path': []}], [])
        details = {language: {} for language in fmt.LOCALES}
        details['en'] = {'70000001': {'monsters': [[1, '70000010'],
                                                   [1, '70000010'],
                                                   [3, '70000010']]}}
        with tempfile.TemporaryDirectory() as folder:
            fmt.write_edges(folder, records, details)
            rows = [row for row in _edges(folder)['edges']
                    if row['kind'] == 'targets']
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['attributes'], {'objective': 1})

    def test_a_quest_that_completes_another_entry_gets_no_counts_edge(self):
        """Only a deed counts another entry; a quest's condition is no such edge."""
        records = _records([{'id': '70000001', 'name': 'A', 'level': 1,
                             'path': []},
                            {'id': '70000002', 'name': 'B', 'level': 1,
                             'path': []}], [])
        details = {language: {} for language in fmt.LOCALES}
        details['en'] = {'70000001': {'completes': [[1, '70000002']]}}
        with tempfile.TemporaryDirectory() as folder:
            fmt.write_edges(folder, records, details)
            data = _edges(folder)
        self.assertEqual([row for row in data['edges']
                          if row['kind'] == 'counts'], [])
        self.assertNotIn('unresolved', data)

    def test_unknown_counted_target_is_reported(self):
        records = _records([{'id': '70000001', 'name': 'A', 'level': 1,
                             'path': []}],
                           [{'id': '70000003', 'name': 'D', 'level': 1,
                             'path': []}])
        details = {language: {} for language in fmt.LOCALES}
        details['en'] = {'70000003': {'completes': [[1, '70000001'],
                                                    [2, '70000999']]}}
        with tempfile.TemporaryDirectory() as folder:
            fmt.write_edges(folder, records, details)
            data = _edges(folder)
        self.assertEqual([row['to']['id'] for row in data['edges']
                          if row['kind'] == 'counts'], ['70000001'])
        self.assertIn('70000999', data['unresolved'])

    def test_a_creature_is_reported_only_when_the_mob_table_exists(self):
        records = _records([{'id': '70000001', 'name': 'A', 'level': 1,
                             'path': []}], [])
        details = {language: {} for language in fmt.LOCALES}
        details['en'] = {'70000001': {'monsters': [[1, '70000010'],
                                                   [1, '70000011']]}}
        with tempfile.TemporaryDirectory() as folder:
            fmt.write_edges(folder, records, details)
            # Without mobs.json every named creature is written, nothing flagged.
            data = _edges(folder)
            self.assertEqual(len([row for row in data['edges']
                                  if row['kind'] == 'targets']), 2)
            self.assertNotIn('unresolved', data)
            (Path(folder) / 'mobs.json').write_text(
                json.dumps({'mobs': {'70000010': {'id': 1879048208}}}),
                encoding='utf-8')
            fmt.write_edges(folder, records, details)
            data = _edges(folder)
            self.assertEqual([row['to']['id'] for row in data['edges']
                              if row['kind'] == 'targets'], ['70000010'])
            self.assertEqual(data['unresolved'], ['70000011'])


class CandidateFieldTest(unittest.TestCase):
    def test_candidate_reaches_the_readable_entry(self):
        core = {'id': '70000001', 'name': 'Kampfgruppe: A', 'l': 79, 'p': [],
                'wg': 'Warband'}
        entry = fmt.entry_to_json(core, 'quests')
        self.assertEqual(entry['warband_candidate'], 'Warband')
        # The Lua record stays as it was: the hint is a catalogue field only.
        self.assertNotIn('warband_candidate', fmt.entry_to_lua(entry, 'quests'))

    def test_entry_without_hint_has_no_field(self):
        core = {'id': '70000002', 'name': 'B', 'l': 1, 'p': []}
        self.assertNotIn('warband_candidate', fmt.entry_to_json(core, 'quests'))


class BuiltCatalogueTest(unittest.TestCase):
    """The built files must show the warband relations the game data proves."""

    @classmethod
    def setUpClass(cls):
        if not (CATALOGUE / 'catalogue.json').is_file():
            raise unittest.SkipTest('catalogue not built')
        cls.catalogue = json.loads(
            (CATALOGUE / 'catalogue.json').read_text(encoding='utf-8'))
        cls.edges = json.loads(
            (CATALOGUE / 'edges-en.json').read_text(encoding='utf-8'))['edges']

    def test_candidates_are_quests_and_deeds_only(self):
        quests = {row['id'] for row in self.catalogue['quests']['en']
                  if row.get('warband_candidate')}
        deeds = {row['id'] for row in self.catalogue['deeds']['en']
                 if row.get('warband_candidate')}
        self.assertTrue(quests and deeds)
        self.assertTrue(all(row['warband_candidate'] == 'Warband'
                            for row in self.catalogue['quests']['en']
                            if row.get('warband_candidate')))
        self.assertTrue(all(row['warband_candidate'] == 'Warbands'
                            for row in self.catalogue['deeds']['en']
                            if row.get('warband_candidate')))

    def test_warband_deeds_count_only_warband_quests(self):
        candidates = {row['id'] for row in self.catalogue['quests']['en']
                      if row.get('warband_candidate')}
        deeds = {row['id'] for row in self.catalogue['deeds']['en']
                 if row.get('warband_candidate')}
        counted = [row for row in self.edges
                   if row['kind'] == 'counts' and row['from']['id'] in deeds]
        self.assertTrue(counted)
        self.assertTrue(all(row['to']['type'] == 'quest' for row in counted))
        self.assertTrue(all(row['to']['id'] in candidates for row in counted))
        # No quest belongs to two warband deeds.
        per_quest = {}
        for row in counted:
            per_quest[row['to']['id']] = per_quest.get(row['to']['id'], 0) + 1
        self.assertTrue(all(count == 1 for count in per_quest.values()))

    def test_a_warband_deed_has_no_prerequisite_to_its_quests(self):
        deeds = {row['id'] for row in self.catalogue['deeds']['en']
                 if row.get('warband_candidate')}
        counted = {row['to']['id'] for row in self.edges
                   if row['kind'] == 'counts' and row['from']['id'] in deeds}
        wrong = [row for row in self.edges
                 if row['kind'] == 'prerequisite' and row['from']['id'] in deeds
                 and row['to']['id'] in counted]
        self.assertEqual(wrong, [])

    def test_a_warband_quest_targets_its_leader(self):
        quests = {row['id'] for row in self.catalogue['quests']['en']
                  if row.get('warband_candidate')}
        targets = [row for row in self.edges
                   if row['kind'] == 'targets' and row['from']['id'] in quests]
        self.assertTrue(targets)
        self.assertTrue(all(row['to']['type'] == 'mob' for row in targets))


if __name__ == '__main__':
    unittest.main()
