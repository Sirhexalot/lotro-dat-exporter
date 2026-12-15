"""Explicit structure fields: deed type/place and quest topic/event/class/origin."""
import json
import os
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from llb.catalogue import structure

CATALOGUE = (Path(os.environ.get('MQL_STRUCTURE_CATALOGUE',
                                Path.home() / '.cache/llb-dist/area-2026-12-15'))
             / 'catalogue.json')

DEED_STRUCTURE = ('regions', 'zones', 'areas', 'place_sources', 'type', 'class',
                  'deed_filter', 'deed_tab', 'deed_group', 'min_level')
QUEST_STRUCTURE = ('regions', 'zones', 'areas', 'place_sources', 'category_id',
                   'topic', 'class', 'origin', 'event', 'world_event_ids')


class TableTest(unittest.TestCase):
    def test_deed_type_table_has_the_seven_kinds_and_classes(self):
        kinds = {value[0] for value in structure.DEED_TYPES.values()}
        self.assertEqual(kinds, {'explorer', 'reputation', 'slayer', 'race',
                                 'lore', 'event', 'class'})
        self.assertEqual(structure.DEED_TYPES['20'][0], 'slayer')
        self.assertEqual(structure.DEED_TYPES['41'], ['class', 'Mariner'])
        self.assertEqual(structure.DEED_TYPES['22'], ['class', None])
        self.assertEqual(structure.DEED_FILTERS['4'], 'slayer')

    def test_human_is_an_origin_key(self):
        self.assertEqual(structure.ORIGIN_CATEGORIES['Human'], 'Human')
        self.assertEqual(structure.ORIGIN_CATEGORIES['Man'], 'Human')

    def test_world_event_aliases_cover_the_festival_sources(self):
        self.assertEqual(structure.WORLD_EVENT_EVENTS['1879098805'], 'yule')
        self.assertEqual(structure.WORLD_EVENT_EVENTS['1879103512'], 'spring')
        self.assertEqual(structure.WORLD_EVENT_EVENTS['1879094943'],
                         'baggins_birthday')

    def test_deed_groups_are_read_from_the_client_record(self):
        line = json.dumps({
            'id': '70008CDB',
            'properties': {'Accomplishment_DeedUIGroups_Array': [
                {'Accomplishment_DeedUIGroup': 3,
                 'Accomplishment_UITab_Array': [17, 18, 25]}]}})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'raw.jsonl'
            path.write_text('{"id":"ignored"}\n' + line + '\n', encoding='utf-8')
            self.assertEqual(structure.load_deed_groups(path), {17: 3, 18: 3, 25: 3})


class CatalogueAnchorTest(unittest.TestCase):
    """Checks the implemented rule against the research report's anchors."""

    @classmethod
    def setUpClass(cls):
        if not CATALOGUE.is_file():
            raise unittest.SkipTest('structure catalogue build not present')
        cls.catalogue = json.loads(CATALOGUE.read_text(encoding='utf-8'))
        cls.deeds_all = cls.catalogue['deeds']['en']
        cls.deeds = [row for row in cls.deeds_all if not row.get('hidden')]
        cls.quests_all = cls.catalogue['quests']['en']
        cls.quests = [row for row in cls.quests_all if not row.get('hidden')]
        cls.area_keys = {row['key'] for row in cls.catalogue['area_tree']}

    def test_deed_types_match_the_report(self):
        self.assertEqual(Counter(row.get('type') for row in self.deeds), {
            'slayer': 2273, 'reputation': 1203, 'class': 674, 'explorer': 503,
            'lore': 501, 'event': 375, 'race': 1,
        })
        self.assertEqual(Counter(row.get('deed_filter') for row in self.deeds), {
            'slayer': 2282, 'reputation': 1262, 'lore': 826, 'explorer': 517,
            None: 643,
        })
        self.assertEqual(sum(1 for row in self.deeds if row.get('type') == 'class'
                             and 'class' not in row), 8)
        self.assertEqual(len({row['deed_tab'] for row in self.deeds}), 79)
        self.assertEqual(len({row['deed_group'] for row in self.deeds}), 10)

    def test_category_deed_coverage_is_exact(self):
        def category(row):
            path = row['path']
            return (len(path) >= 3 and path[0]['key'] == 'section:more'
                    and path[1]['key'].startswith('section:')
                    and path[2]['key'].startswith('category:'))

        def split(rows):
            counts = Counter('unique' if len(row['zones']) == 1 else
                             'multi' if len(row['zones']) > 1 else 'none'
                             for row in rows)
            return counts['unique'], counts['multi'], counts['none']

        all_category = [row for row in self.deeds_all if category(row)]
        visible_category = [row for row in self.deeds if category(row)]
        self.assertEqual(len(all_category), 2930)
        self.assertEqual(split(all_category), (651, 90, 2189))
        self.assertEqual(len(visible_category), 2925)
        self.assertEqual(split(visible_category), (651, 89, 2185))

    def test_swanfleet_cardolan_and_mines_of_moria_anchors(self):
        def category(row):
            path = row['path']
            return (len(path) >= 3 and path[0]['key'] == 'section:more'
                    and path[1]['key'].startswith('section:')
                    and path[2]['key'].startswith('category:'))
        sub = [row for row in self.deeds if category(row)]
        swan = [row for row in sub if row['deed_tab'] == 71]
        self.assertEqual(len(swan), 80)
        self.assertEqual(sum(1 for row in swan if len(row['zones']) == 1), 28)
        self.assertEqual(sum(1 for row in swan if len(row['zones']) > 1), 3)
        empty = [row for row in swan if not row['zones']]
        self.assertEqual(len(empty), 49)
        self.assertTrue(all(row['name'].startswith('Delvings:') for row in empty))
        moria = [row for row in sub if row['deed_tab'] == 28]
        self.assertEqual(len(moria), 52)
        self.assertTrue(all(row['zones'] == ['zone:Moria'] for row in moria))

    def test_quest_topic_counts_match_the_report(self):
        # 15,128 catalogue-visible; the website hides 6 TBD-titled entries,
        # leaving 15,122 (regional 10,165 instead of 10,171).
        self.assertEqual(len(self.quests), 15128)
        self.assertEqual(Counter(row['topic'] for row in self.quests), {
            'regional': 10171, 'epic': 1551, 'mission': 699, 'instance': 628,
            'event': 652, 'task': 540, 'class': 181, 'craft': 154,
            'allegiance': 148, 'neighbour': 111, 'special': 99, 'origin': 93,
            'reputation': 46, 'delving': 42, 'housing': 13,
        })

    def test_festival_class_and_human_origin_anchors(self):
        category59 = [row for row in self.quests
                      if any(part['key'] == 'category:59' for part in row['path'])]
        self.assertEqual(len(category59), 179)
        self.assertEqual(sum(1 for row in self.quests if row['topic'] == 'event'), 652)
        empty = [row for row in category59 if not row.get('event')]
        self.assertEqual(len(empty), 27)
        self.assertEqual(sum(1 for row in empty if not row.get('world_event_ids')), 25)
        self.assertEqual(sum(1 for row in self.quests if row['topic'] == 'class'), 181)
        self.assertEqual(sum(1 for row in self.quests if row.get('class')), 290)
        origins = Counter(row['origin'] for row in self.quests if row.get('origin'))
        self.assertEqual(sum(origins.values()), 93)
        self.assertEqual(origins['Human'], 13)

    def test_every_evidenced_event_is_topic_event(self):
        evidenced = [row for row in self.quests if row.get('event')]
        self.assertEqual(len(evidenced), 625)
        self.assertEqual(sum(1 for row in evidenced if row['topic'] != 'event'), 0)
        self.assertEqual(Counter(row['event'] for row in evidenced)['thorins_hall_craft'], 20)
        self.assertEqual(Counter(row['event'] for row in evidenced)['yule'], 82)
        # Origin and class fields stay consistent with their own topic buckets;
        # class is only a permission list unless the category itself is class.
        self.assertEqual(sum(1 for row in self.quests
                             if row.get('origin') and row['topic'] != 'origin'), 0)
        self.assertEqual(sum(1 for row in self.quests
                             if row.get('class') and row['topic'] != 'class'), 109)

    def test_quest_geography_and_theme_other_gaps(self):
        topic_zones = Counter('unique' if len(row['zones']) == 1 else
                              'multi' if len(row['zones']) > 1 else 'none'
                              for row in self.quests)
        self.assertEqual(topic_zones, Counter({'unique': 13948, 'none': 1180}))
        other = [row for row in self.quests if row['path'][0]['key'] == 'theme:other']
        self.assertEqual(len(other), 761)
        self.assertEqual(sum(1 for row in other if row['zones']), 163)
        self.assertEqual(sum(1 for row in other if not row['zones']), 598)
        # A regional path place is never replaced by a broader alias/cluster.
        for row in self.quests:
            path_zone = next((part['key'] for part in row['path']
                              if part['key'].startswith('zone:')), None)
            if path_zone:
                self.assertEqual(row['zones'], [path_zone], row['id'])

    def test_deed_min_level_comes_from_the_client_field(self):
        self.assertEqual(len(self.deeds_all), 5536)
        self.assertTrue(all(isinstance(row.get('min_level'), int)
                            for row in self.deeds_all))
        by_id = {row['id']: row for row in self.deeds_all}
        self.assertEqual(by_id['700001DA']['min_level'], 39)
        self.assertEqual(by_id['700624DE']['min_level'], 1)
        self.assertEqual(by_id['70000E38']['min_level'], 10)
        self.assertEqual(sum(1 for row in self.deeds_all
                             if row['min_level'] != row['level']), 3217)

    def test_language_neutral_fields_are_sorted_and_identical(self):
        for family, fields in (('deeds', DEED_STRUCTURE), ('quests', QUEST_STRUCTURE)):
            maps = {locale: {row['id']: row for row in self.catalogue[family][locale]}
                    for locale in ('en', 'de', 'fr')}
            for ident, english in maps['en'].items():
                for locale in ('de', 'fr'):
                    other = maps[locale][ident]
                    for field in fields:
                        self.assertEqual(english.get(field), other.get(field),
                                         (family, ident, locale, field))
                for field in ('regions', 'zones', 'areas', 'place_sources',
                              'class', 'world_event_ids'):
                    value = english.get(field)
                    if isinstance(value, list):
                        self.assertEqual(value, sorted(value), (family, ident, field))
                        self.assertEqual(len(value), len(set(value)),
                                         (family, ident, field))
                for key in english.get('regions', []) + english.get('zones', []) + \
                        english.get('areas', []):
                    self.assertIn(key, self.area_keys, (family, ident, key))


if __name__ == '__main__':
    unittest.main()
