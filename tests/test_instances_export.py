import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'exporters'))
from exporters.export_instance_finder import build as build_raw
from llb.catalogue.instances import build as build_catalogue


LANGS = ('en', 'de', 'fr')


def localized(prefix):
    return {lang: '%s %s' % (prefix, lang) for lang in LANGS}


def template(ident, name, category=4, kind=2, group_size=None):
    return {'id': '%08X' % ident, 'class_index': 1368, 'properties': {
        'PrivateEncounterTemplate_Name': {'texts': localized(name)},
        'WorldJoin_EncounterCategory': category,
        'WorldJoin_EncounterType': kind,
        'Skirmish_Template_GroupSizeArray': group_size or [6],
        'PrivateEncounterTemplate_MaxPlayers': 12,
        'Skirmish_Template_MinLevelScale': 20,
        'Skirmish_Template_MaxLevelScale': 150,
        'Skirmish_Template_DifficultyTierArray': [1, 2],
    }}


class InstanceExportTest(unittest.TestCase):
    def setUp(self):
        self.control = {'id': '70000001', 'class_index': 2606, 'properties': {
            'WorldJoin_AvailablePETemplates_Array': [0x70000010, 0x70000010],
            'WorldJoinControl_InstanceGroups': [{
                'WorldJoinControl_Grouped_Instance_List': [0x70000011],
                'WorldJoinControl_Instance_Group_Label': 7,
            }],
        }}
        self.labels = {
            'WJEncounterCategory': {4: localized('Cluster')},
            'WJEncounterType': {2: localized('Type')},
            'WJInstanceGroup': {7: localized('Group')},
        }

    def test_control_join_and_epic_battle(self):
        result = build_raw([self.control], [template(0x70000010, 'Dungeon'),
                                             template(0x70000011, 'Battle')],
                           self.labels)
        self.assertEqual([row['id'] for row in result['instances']],
                         ['70000010', '70000011'])
        self.assertEqual([row['picker'] for row in result['instances']],
                         ['available', 'epic_battle'])
        self.assertEqual(result['instances'][1]['group_label'], localized('Group'))

    def test_missing_translation_is_an_error(self):
        row = template(0x70000010, 'Dungeon')
        row['properties']['PrivateEncounterTemplate_Name']['texts'].pop('fr')
        with self.assertRaisesRegex(ValueError, 'Missing translated name'):
            build_raw([self.control], [row, template(0x70000011, 'Battle')],
                      self.labels)

    def test_category_less_template_is_kept_without_edge(self):
        row = template(0x70000010, 'Muckle', category=None)
        raw = build_raw([self.control], [row, template(0x70000011, 'Battle')],
                        self.labels)
        self.assertEqual(len(raw['instances']), 2)
        self.assertEqual(raw['instances'][0]['cluster'], {})
        self.assertIsNone(raw['instances'][0]['category'])
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'source.json'
            source.write_text(json.dumps(raw), encoding='utf-8')
            instances, edges = build_catalogue(source, Path(folder) / 'out')
        missing = next(entry for entry in instances if entry['id'] == '70000010')
        self.assertTrue(missing['cluster_missing'])
        self.assertIsNone(missing['cluster_id'])
        self.assertEqual(len(edges), 1)
        self.assertEqual(edges[0]['from']['id'], '70000011')

    def test_edges_dedupe_join_and_counts(self):
        raw = {'instances': [
            {'id': '70000010', 'name': localized('Dungeon'), 'category': 4,
             'cluster': localized('Cluster'), 'type': 2, 'type_label': localized('Type'),
             'group': None, 'group_label': {}, 'picker': 'available',
             'group_sizes': [6], 'max_players': 12, 'level_min': 20, 'level_max': 150,
             'difficulties': [1, 2]},
            {'id': '70000011', 'name': localized('Battle'), 'category': 5,
             'cluster': localized('Raid'), 'type': 2, 'type_label': localized('Type'),
             'group': 7, 'group_label': localized('Group'), 'picker': 'epic_battle',
             'group_sizes': [12], 'max_players': 12, 'level_min': 20, 'level_max': 150,
             'difficulties': [1]},
        ]}
        raw['instances'].append(dict(raw['instances'][0]))
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'source.json'
            source.write_text(json.dumps(raw), encoding='utf-8')
            rows, edges = build_catalogue(source, Path(folder) / 'out')
            payload = json.loads((Path(folder) / 'out/instance-edges.json').read_text())
            self.assertEqual(len(rows), 2)
            self.assertEqual(len({row['cluster_id'] for row in rows}), 2)
            self.assertEqual(len(edges), 2)
            self.assertEqual(payload['edges'][0]['kind'], 'part_of')
            self.assertEqual(payload['edges'][0]['to'], {'type': 'cluster', 'id': '4'})
            self.assertEqual(payload['edges'][0]['attributes'], {})


if __name__ == '__main__':
    unittest.main()
