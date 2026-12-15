"""The edge vocabulary, the edge files and the generated ERD must agree."""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import format as fmt
from llb.catalogue.edges import (
    EDGE_KINDS, EDGE_KIND_BY_NAME, ENTITIES, emitted, vocabulary)

ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = Path(os.environ.get(
    'MQL_ERD_CATALOGUE', Path.home() / '.cache/llb-dist/epic-2026-12-15'))
ERD = ROOT / 'docs' / 'erd.md'


def load_builder():
    spec = importlib.util.spec_from_file_location(
        'build_erd', ROOT / 'tools' / 'build_erd.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class VocabularyTest(unittest.TestCase):
    def test_order_is_stable_and_unique(self):
        names = vocabulary()
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(names, [kind.name for kind in EDGE_KINDS])
        self.assertIn('member_of', names)
        self.assertIn('part_of', [k.name for k in emitted()])

    def test_every_source_and_target_is_a_known_entity(self):
        known = {entity.key for entity in ENTITIES}
        for kind in EDGE_KINDS:
            self.assertTrue(set(kind.source) <= known, kind.name)
            self.assertTrue(set(kind.target) <= known, kind.name)

    def test_an_edge_file_name_belongs_to_an_emitted_kind(self):
        artifacts = {kind.artifact for kind in emitted()}
        self.assertEqual(artifacts, {'edges-<language>.json', 'item-edges.json',
                                     'recipe-edges.json', 'vendor-edges.json',
                                     'container-edges.json', 'instance-edges.json'})
        self.assertEqual(EDGE_KIND_BY_NAME['dropped_in'].artifact,
                         'container-edges.json')
        self.assertEqual(EDGE_KIND_BY_NAME['part_of'].artifact, 'instance-edges.json')


class RewardProjectionTest(unittest.TestCase):
    """A granted reward keeps the id, so the edge can point at it."""

    def test_non_item_rewards_keep_their_id(self):
        self.assertEqual(fmt.rewards_to_json([['t', 'Erkunder', '70000CFD']]),
                         [{'kind': 'title', 'name': 'Erkunder',
                           'reward_id': '70000CFD'}])
        self.assertEqual(fmt.rewards_to_json([['v', 'Mitgefühl', '268438077']]),
                         [{'kind': 'virtue', 'name': 'Mitgefühl',
                           'reward_id': '268438077'}])
        # The Lua row stays two fields: the id is a JSON detail only.
        self.assertEqual(fmt.rewards_to_lua(
            [{'kind': 'title', 'name': 'Erkunder', 'reward_id': '70000CFD'}]),
            [['t', 'Erkunder']])

    def test_prerequisite_target_type_comes_from_the_catalogue(self):
        """Quests and deeds share one id space; the target decides the type."""
        records = {language: {
            'quests': [{'id': '70000001', 'name': 'A', 'level': 1, 'path': [],
                        'requires_quests': ['70000002', '70000003', '70000009']},
                       {'id': '70000002', 'name': 'C', 'level': 1, 'path': []}],
            'deeds': [{'id': '70000003', 'name': 'B', 'level': 1, 'path': []}],
        } for language in fmt.LOCALES}
        with tempfile.TemporaryDirectory() as folder:
            fmt.write_edges(folder, records, {language: {} for language in fmt.LOCALES})
            data = json.loads((Path(folder) / 'edges-en.json').read_text(encoding='utf-8'))
        targets = {row['to']['id']: row['to']['type'] for row in data['edges']
                   if row['kind'] == 'prerequisite'}
        self.assertEqual(targets['70000002'], 'quest')
        self.assertEqual(targets['70000003'], 'deed')
        # A target the catalogue does not hold is reported, not guessed.
        self.assertNotIn('70000009', targets)
        self.assertEqual(data['unresolved'], ['70000009'])

    def test_reward_and_grants_edges_from_one_detail(self):
        records = {language: {'quests': [{'id': '70000001', 'name': 'A',
                                          'level': 1, 'path': [], 'rewards': []}],
                              'deeds': []} for language in fmt.LOCALES}
        details = {language: ({'70000001': {'rewards': [
            {'kind': 'item', 'name': 'Ring', 'item_id': '70000003', 'count': 2},
            {'kind': 'trait', 'name': 'Novize', 'reward_id': '70000555'}],
            'steps': [{'index': '1', 'detections': [[0, '70000617']],
                       'conditions': 1, 'required': 0}]}}
                    if language == 'en' else {}) for language in fmt.LOCALES}
        with tempfile.TemporaryDirectory() as folder:
            fmt.write_edges(folder, records, details)
            data = json.loads((Path(folder) / 'edges-en.json').read_text(encoding='utf-8'))
        kinds = {row['kind']: row for row in data['edges']}
        self.assertEqual(kinds['reward']['to'], {'type': 'item', 'id': '70000003'})
        self.assertEqual(kinds['grants']['to'], {'type': 'trait', 'id': '70000555'})
        self.assertEqual(kinds['detects']['to'], {'type': 'landmark', 'id': '70000617'})
        self.assertEqual(kinds['detects']['attributes'], {'condition': 0})
        self.assertEqual(data['vocabulary'], vocabulary())

    def test_bestowed_by_follows_and_deduplication(self):
        records = {language: {
            'quests': [{'id': '70000001', 'name': 'A', 'level': 1, 'path': [],
                        'next_quest': '70000002'},
                       {'id': '70000002', 'name': 'B', 'level': 1, 'path': []}],
            'deeds': [{'id': '70000003', 'name': 'C', 'level': 1, 'path': []}],
        } for language in fmt.LOCALES}
        details = {language: {} for language in fmt.LOCALES}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            source = path / 'giver-source.json'
            source.write_text(json.dumps(_giver_source()), encoding='utf-8')
            fmt.write_npcs(path, source)
            ids = {'70000001': '70000010', '70000003': '70000010',
                   '70000002': '70000099'}
            fmt.write_edges(path, records, details, ids)
            data = json.loads((path / 'edges-en.json').read_text(encoding='utf-8'))
        rows = data['edges']
        self.assertEqual([row for row in rows if row['kind'] == 'follows'], [{
            'from': {'type': 'quest', 'id': '70000001'},
            'to': {'type': 'quest', 'id': '70000002'},
            'kind': 'follows', 'attributes': {}, 'source': 'nq'}])
        bestowers = [row for row in rows if row['kind'] == 'bestowed_by']
        self.assertEqual(len(bestowers), 2)
        self.assertEqual({row['from']['id'] for row in bestowers},
                         {'70000001', '70000003'})
        self.assertEqual({row['to']['id'] for row in bestowers}, {'70000010'})
        duplicate = bestowers[0]
        self.assertEqual(fmt._unique_edges([duplicate, dict(duplicate)]), [duplicate])


def _giver_source():
    return {'givers': {'70000010': {'name': {'de': 'Geber', 'en': 'Giver',
                                             'fr': 'Donneur'}}}}


class CardinalityTest(unittest.TestCase):
    def test_degree_and_optional_cardinalities(self):
        builder = load_builder()
        def edge(source, target):
            return {'from': {'id': source}, 'to': {'id': target}}

        one_to_one = [edge('a', 'x')]
        self.assertEqual(builder.relation_grades(one_to_one, {'a'}, {'x'}),
                         (1, True, 1, True))
        many_to_one = [edge('a', 'x'), edge('b', 'x')]
        self.assertEqual(builder.relation_grades(many_to_one, {'a', 'b'}, {'x'}),
                         (1, True, 2, True))
        many_to_many = [edge('a', 'x'), edge('a', 'y'), edge('b', 'x')]
        self.assertEqual(builder.relation_grades(
            many_to_many, {'a', 'b', 'c'}, {'x', 'y'}),
            (2, False, 2, True))
        self.assertEqual(builder.cardinality(1, True), '||')
        self.assertEqual(builder.cardinality(1, False), 'o|')
        self.assertEqual(builder.cardinality(2, True), '}|')
        self.assertEqual(builder.cardinality(2, False), '}o')


class BuiltCatalogueTest(unittest.TestCase):
    """The built files must stay inside the vocabulary and the document."""

    @classmethod
    def setUpClass(cls):
        if not (CATALOGUE / 'catalogue.json').is_file():
            raise unittest.SkipTest('catalogue not built')
        cls.builder = load_builder()

    def test_edge_files_name_only_emitted_kinds(self):
        for path in sorted(CATALOGUE.glob('*-edges*.json')):
            data = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(data['vocabulary'], vocabulary(), path.name)
            for row in data['edges']:
                kind = EDGE_KIND_BY_NAME[row['kind']]
                self.assertIsNotNone(kind.artifact, '%s: %s' % (path.name, row['kind']))
                self.assertEqual(kind.artifact,
                                 'edges-<language>.json'
                                 if path.name.startswith('edges-')
                                 else path.name)

    def test_edge_ends_stay_inside_the_vocabulary(self):
        """A kind names its allowed source and target types; the file must obey."""
        for path in sorted(CATALOGUE.glob('*-edges*.json')):
            data = json.loads(path.read_text(encoding='utf-8'))
            for row in data['edges']:
                kind = EDGE_KIND_BY_NAME[row['kind']]
                self.assertIn(row['from']['type'], kind.source,
                              '%s: %s from %s' % (path.name, kind.name,
                                                  row['from']['type']))
                self.assertIn(row['to']['type'], kind.target,
                              '%s: %s to %s' % (path.name, kind.name,
                                                row['to']['type']))

    def test_generated_document_is_current(self):
        expected = self.builder.document(CATALOGUE)
        self.assertEqual(ERD.read_text(encoding='utf-8'), expected,
                         'docs/erd.md is stale, run tools/build_erd.py')


if __name__ == '__main__':
    unittest.main()
