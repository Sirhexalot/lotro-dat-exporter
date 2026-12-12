"""Relics: the class-2219 family, its resolved mods and its sources."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from llb.catalogue.relics import build

LANGS = ('de', 'en', 'fr')
RELIC = 0x70000001
PLAIN = 0x70000002
CURVE = 0x70000100
SEALED = '70000400'
NORMAL = '70000411'
HERITAGE = '70000300'


def texts(name):
    return {'value': name, 'texts': {language: name for language in LANGS}}


def relic(ident, name, full=True):
    properties = {
        'Runic_Name': {'value': name['en'], 'texts': dict(name)},
        'Runic_Tier': 2 if full else 1,
        'Runic_Level': 50 if full else 1,
        'Runic_Type': 2 if full else 1,
        'Relic_ValidContainerSlots': 1376256 if full else 65536,
        'Runic_Deconstruction_Value': 9 if full else 1,
    }
    if full:
        properties.update({
            'Runic_RequiredItemLevel': 45,
            'Usage_MinLevel': 40,
            'Relic_Group': 1,
            'Runic_ExaminationIcon': 123,
            'Runic_Deconstruction_TrophyListTemplate': 0x70000202,
            'Usage_RequiredClassList': [194],
            'Mod_Array': [
                # A curve: 1 -> 10, 100 -> 100; the relic's item level is 50.
                {'Mod_Modified': 1, 'Mod_Op': 7, 'Mod_Progression': CURVE},
                # A constant percentage: the client stores 0.025.
                {'Mod_Modified': 2, 'Mod_Op': 7, 'Stat_Percent': 0.025},
                # A constant stat with the client's own effect text.
                {'Mod_Modified': 3, 'Mod_Op': 7, 'Stat_Text': 5,
                 'Mod_DescriptionOverride': {
                     'value': 'A test effect',
                     'texts': {language: 'A test effect' for language in LANGS},
                     'key': 'key:1:2'}},
            ],
            'Runic_Mod_Array': [{'Runic_Mod_Modified': 4, 'Runic_Mod_Progression': CURVE}],
            'EffectGenerator_RunicEffectList': [
                {'EffectGenerator_EffectID': 1879000001}],
        })
    else:
        properties['Runic_Name'] = {'value': name['en'], 'texts': dict(name)}
    return {'id': '%08X' % ident, 'class_index': 2219, 'properties': properties}


def write(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')


class RelicBuildTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.root = root
        write(root / 'relics-raw.json', {
            'schema': 1, 'kind': 'relics', 'class_index': 2219, 'count': 2,
            'records': {'%08X' % RELIC: relic(RELIC, {
                'de': 'Kupferne Fassung', 'en': 'Copper Setting',
                'fr': 'Monture de cuivre'}),
                        '%08X' % PLAIN: relic(PLAIN, {
                            'de': 'Schlichte Rune', 'en': 'Plain Rune',
                            'fr': 'Rune simple'}, full=False)},
        })
        write(root / 'containers-raw.json', {'items': {
            SEALED: {'id': SEALED, 'class_index': 796, 'properties': {
                'Name': texts('Sealed Setting'),
                'ItemAdvancement_RunicToCreate': RELIC}},
            NORMAL: {'id': NORMAL, 'class_index': 796, 'properties': {
                'Name': texts('A normal item')}},
        }})
        write(root / 'loot-tables.json', {'tables': {
            '70000200': {'kind': 'relicsList', 'entries': [
                {'relicId': RELIC, 'dropFrequency': 0.2}]},
            '70000201': {'kind': 'relicsTreasureGroup', 'entries': [
                {'relicId': RELIC, 'weight': 3}]},
            '70000202': {'kind': 'trophyList', 'entries': [
                {'itemId': int(HERITAGE, 16), 'dropFrequency': 0.25}]},
        }})
        write(root / 'stats.json', {'stats': [
            {'id': 1, 'key': 'Stat_Test', 'legacy_key': 'VITALITY',
             'type': 'INTEGER', 'percentage': False, 'names': {}},
            {'id': 2, 'key': 'Combat_PartialEvade_Mitigation_Mod',
             'legacy_key': 'PARTIAL_EVADE_MITIGATION_PERCENTAGE',
             'type': 'FLOAT', 'percentage': True, 'names': {}},
            {'id': 3, 'key': 'Stat_Text', 'type': 'INTEGER',
             'percentage': False, 'names': {}},
            {'id': 4, 'key': 'Combat_Damage_Mod', 'type': 'FLOAT',
             'percentage': False, 'names': {}},
        ]})
        write(root / 'progressions.json', {'progressions': {
            '%08X' % CURVE: [[1, 10.0], [100, 100.0]]}})
        write(root / 'items.json', {'items': {
            HERITAGE: {'name': {language: 'Heritage Rune' for language in LANGS}}}})
        write(root / 'effects.json', {'effects': [
            {'id': 1879000001, 'name': {language: 'Test Effect' for language in LANGS},
             'icon': 5}]})
        write(root / 'classes.json', {'classes': [
            {'id': 1879000002, 'code': 194, 'key': 'Warden',
             'name': {language: 'Warden' for language in LANGS}}]})
        self.output = root / 'relics.json'
        self.data = build(root / 'relics-raw.json', self.output,
                          root / 'containers-raw.json', root / 'loot-tables.json',
                          root / 'items.json', root / 'stats.json',
                          root / 'progressions.json', root / 'effects.json',
                          root / 'classes.json')

    def tearDown(self):
        self.folder.cleanup()

    def test_relic_with_every_field(self):
        row = self.data['relics']['%08X' % RELIC]
        self.assertEqual(row['name'], {
            'de': 'Kupferne Fassung', 'en': 'Copper Setting',
            'fr': 'Monture de cuivre'})
        self.assertEqual((row['tier'], row['item_level'], row['type']),
                         (2, 50, 2))
        self.assertEqual((row['required_item_level'], row['min_level']), (45, 40))
        self.assertEqual((row['group'], row['container_slots']), (1, 1376256))
        self.assertEqual(row['types'], ['SETTING'])
        self.assertEqual(row['slots'], ['MAIN_HAND', 'RANGED_ITEM', 'CLASS_SLOT'])
        self.assertEqual(row['deconstruction_value'], 9)
        self.assertEqual(row['icon'], 123)
        self.assertEqual(row['required_classes'], [
            {'code': 194, 'key': 'Warden',
             'name': {language: 'Warden' for language in LANGS}}])
        # The curve at item level 50 interpolates to 54.55; the INTEGER stat is 55.
        self.assertEqual(row['stats'][0], {
            'stat': 'VITALITY', 'operation': 7,
            'progression': '%08X' % CURVE, 'value': 55})
        # A percentage is written as percent, not as the client's fraction.
        self.assertEqual(row['stats'][1], {
            'stat': 'PARTIAL_EVADE_MITIGATION_PERCENTAGE',
            'operation': 7, 'value': 2.5})
        # The override rides on its stat, with the client's own key.
        self.assertEqual(row['stats'][2]['value'], 5)
        self.assertEqual(row['stats'][2]['description_override']['en'], 'A test effect')
        self.assertEqual(row['stats'][2]['description_override_key'], 'key:1:2')
        self.assertEqual(row['extra_stats'], [{
            'stat': 'Combat_Damage_Mod',
            'progression': '%08X' % CURVE, 'value': 54.55}])
        self.assertNotIn('operation', row['extra_stats'][0])
        self.assertEqual(row['effects'][0]['id'], 1879000001)
        self.assertEqual(row['effects'][0]['icon'], 5)
        self.assertEqual(row['sealed_items'], [{
            'id': SEALED, 'name': {language: 'Sealed Setting'
                                   for language in LANGS}}])
        self.assertEqual(row['relic_lists'], [
            {'table': '70000200', 'drop_frequency': 0.2}])
        self.assertEqual(row['treasure_groups'], [
            {'table': '70000201', 'weight': 3}])
        self.assertEqual(row['refund']['trophy_list'], '70000202')
        self.assertEqual(row['refund']['items'], [{
            'item': HERITAGE,
            'name': {language: 'Heritage Rune' for language in LANGS},
            'chance': 0.25}])

    def test_a_relic_without_optional_fields_keeps_them_out(self):
        row = self.data['relics']['%08X' % PLAIN]
        for key in ('required_item_level', 'min_level', 'group', 'stats',
                    'extra_stats', 'effects', 'sealed_items', 'relic_lists',
                    'treasure_groups', 'refund', 'required_classes'):
            self.assertNotIn(key, row)
        self.assertEqual(row['name'], {'de': 'Schlichte Rune', 'en': 'Plain Rune',
                                       'fr': 'Rune simple'})
        # No null, no 0 and no "unknown" anywhere in the row.
        def walk(value):
            if isinstance(value, dict):
                for item in value.values():
                    walk(item)
            elif isinstance(value, list):
                for item in value:
                    walk(item)
            else:
                self.assertIsNotNone(value)
                self.assertNotEqual(value, 'unknown')
        walk(row)
        self.assertEqual(row['deconstruction_value'], 1)
        self.assertEqual(row['types'], ['RUNE'])
        self.assertEqual(row['slots'], ['MAIN_HAND'])

    def test_a_normal_item_is_not_a_relic(self):
        self.assertNotIn(NORMAL, self.data['relics'])
        self.assertEqual(self.data['count'], 2)
        self.assertEqual(set(self.data['relics']),
                         {'%08X' % RELIC, '%08X' % PLAIN})
        # The normal item is in the container export but names no relic.
        self.assertEqual(self.data['counts']['sealed_items'], 1)

    def test_counts_state_the_distributions(self):
        counts = self.data['counts']
        self.assertEqual(counts['relics'], 2)
        self.assertEqual(counts['stats'], 3)
        self.assertEqual(counts['unresolved_stats'], 0)
        self.assertEqual(counts['by_type'], {'1': 1, '2': 1})
        self.assertEqual(counts['by_tier'], {'1': 1, '2': 1})
        self.assertEqual(counts['by_level'], {'1': 1, '50': 1})
        self.assertEqual(counts['with_source'], 1)
        self.assertEqual(counts['without_source'], 1)
        self.assertEqual(counts['without_name_de'], 0)

    def test_the_written_file_names_its_inputs(self):
        data = json.loads(self.output.read_text(encoding='utf-8'))
        self.assertEqual(data['kind'], 'relics')
        self.assertIn('relics-raw.json', data['sources'])
        self.assertIn('stats.json', data['sources'])


if __name__ == '__main__':
    unittest.main()
