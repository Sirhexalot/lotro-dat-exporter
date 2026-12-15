"""Lua records carry the language-neutral structure fields and deed min_level."""
import json
import os
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import format as fmt
from llb.writers import lua_writer

CATALOGUE = (Path(os.environ.get('MQL_LUA_STRUCTURE_CATALOGUE',
                                 Path.home() / '.cache/llb-dist/area-2026-12-15'))
             / 'catalogue.json')
CLIENT_EINGABEN = Path(os.environ.get('MQL_EINGABEN',
                                      Path.home() / '.cache/llb-eingaben-2026-12-12'))
CLIENT_DEEDS = CLIENT_EINGABEN / 'full-dat-en-de-fr-2026-12-09' / 'deeds.json'

EXISTING_KEYS = {
    'id', 'name', 'l', 'p', 'd', 's', 't', 'rw', 'lp', 'rf', 'rp', 'dy',
    'ix', 'gr', 'v', 'vo', 'g', 'gt', 'tb', 'mp', 'replaced_by', 'sc', 'ls',
    'nq', 'tl', 'pq', 'h', 'hz', 'vb', 'vl', 'x', 'ex', 'blk', 'k', 'n',
    'c', 'i', 'gm', 'map', 'lat', 'lon', 'did', 'territory', 'species',
    'source', 'step',
}


class LuaKeyTest(unittest.TestCase):
    def test_new_keys_do_not_collide_with_existing_record_keys(self):
        new_keys = set(fmt.STRUCTURE_LUA.values()) | {fmt.DEED_MIN_LEVEL_LUA}
        self.assertEqual(new_keys & EXISTING_KEYS, set())

    def test_entry_to_lua_maps_structure_fields_and_keeps_existing_min_level_keys(self):
        deed = {
            'id': '70000001', 'name': 'Deed', 'level': 44, 'path': [],
            'regions': ['region:Eriador'], 'zones': ['zone:The Trollshaws'],
            'areas': [], 'place_sources': ['path:zone:The Trollshaws'],
            'type': 'class', 'class': 'Lore-master', 'deed_filter': 'lore',
            'deed_tab': 9, 'deed_group': 7, 'min_level': 39,
        }
        record = fmt.entry_to_lua(deed, 'deeds')
        self.assertEqual(record['rg'], ['region:Eriador'])
        self.assertEqual(record['zn'], ['zone:The Trollshaws'])
        self.assertNotIn('ar', record)
        self.assertEqual(record['ty'], 'class')
        self.assertEqual(record['cl'], 'Lore-master')
        self.assertEqual(record['df'], 'lore')
        self.assertEqual(record['dt'], 9)
        self.assertEqual(record['dg'], 7)
        self.assertEqual(record['ml'], 39)
        self.assertNotIn('vl', record)
        self.assertNotIn('place_sources', record)

        quest = {
            'id': '70000002', 'name': 'Quest', 'level': 50, 'path': [],
            'regions': [], 'zones': ['zone:Bree-land'], 'areas': [],
            'place_sources': [], 'category_id': 37, 'topic': 'class',
            'class': ['Hunter'], 'min_level': 45,
        }
        record = fmt.entry_to_lua(quest, 'quests')
        self.assertNotIn('rg', record)
        self.assertEqual(record['zn'], ['zone:Bree-land'])
        self.assertNotIn('ar', record)
        self.assertEqual(record['ci'], 37)
        self.assertEqual(record['tp'], 'class')
        self.assertEqual(record['cl'], ['Hunter'])
        self.assertEqual(record['vl'], 45)
        self.assertNotIn('ml', record)

    def test_write_lua_emits_the_compact_keys(self):
        deed = {
            'id': '70000001', 'name': 'Deed', 'level': 44, 'path': [],
            'regions': ['region:Eriador'], 'zones': [], 'areas': [],
            'place_sources': [], 'type': 'class', 'class': 'Lore-master',
            'deed_filter': 'lore', 'deed_tab': 9, 'deed_group': 7,
            'min_level': 39,
        }
        quest = {
            'id': '70000002', 'name': 'Quest', 'level': 1, 'path': [],
            'regions': ['region:Eriador'], 'zones': ['zone:The Shire'],
            'areas': [], 'place_sources': [], 'category_id': 59,
            'topic': 'event', 'event': 'yule', 'world_event_ids': [1879098805],
        }
        records = {locale: {'quests': [dict(quest)],
                            'deeds': [dict(deed)]} for locale in fmt.LOCALES}
        details = {locale: {'70000002': {'description': '', 'steps': [],
                                         'targets': []}}
                   for locale in fmt.LOCALES}
        payload = {
            'schema': fmt.SCHEMA, 'builder_schema': 3, 'sources': {},
            'source_manifest': {}, 'locales': list(fmt.LOCALES),
            'counts': {locale: {'quests': 1, 'deeds': 1}
                       for locale in fmt.LOCALES},
            'english_fallback_texts': {locale: {}
                                       for locale in fmt.LOCALES},
            'area_names': {}, 'area_tree': [], 'detail_files': {},
            'quests': {locale: [dict(quest)] for locale in fmt.LOCALES},
            'deeds': {locale: [dict(deed)] for locale in fmt.LOCALES},
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            catalogue_dir = root / 'catalogue'
            output = root / 'lua'
            for locale in fmt.LOCALES:
                fmt.write_json(catalogue_dir / fmt.detail_file_name(locale), {
                    'schema': fmt.SCHEMA, 'generator_version': fmt.__version__,
                    'locale': locale, 'entries': details[locale]})
            fmt.write_json(catalogue_dir / 'catalogue.json', payload)
            lua_writer.write_lua(catalogue_dir, output,
                                 catalogue=payload, details=details)
            deeds = (output / 'Deeds_en.lua').read_text(encoding='utf-8')
            quests = (output / 'Quests_en.lua').read_text(encoding='utf-8')
        self.assertIn('["ty"]="class"', deeds)
        self.assertIn('["cl"]="Lore-master"', deeds)
        self.assertIn('["rg"]={"region:Eriador"}', deeds)
        self.assertNotIn('["zn"]', deeds)
        self.assertIn('["ml"]=39', deeds)
        self.assertIn('["tp"]="event"', quests)
        self.assertIn('["ev"]="yule"', quests)
        self.assertIn('["wi"]={1879098805}', quests)
        self.assertIn('["ci"]=59', quests)


class CatalogueLuaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CATALOGUE.is_file():
            raise unittest.SkipTest('new catalogue build not present')
        cls.catalogue, cls.details = fmt.load(CATALOGUE.parent)
        cls.records = {}
        for locale in fmt.LOCALES:
            quests, deeds, _ = lua_writer.build_records(
                cls.catalogue, cls.details, locale)
            cls.records[locale] = {
                'quests': {row['id']: row for row in quests},
                'deeds': {row['id']: row for row in deeds},
            }

    def test_deed_anchor_cases(self):
        deeds = self.records['en']['deeds']
        row = deeds['700624DE']
        self.assertEqual(row['ty'], 'reputation')
        self.assertEqual(row['rg'], ['region:Eriador'])
        self.assertEqual(row['zn'], ['zone:Swanfleet'])
        self.assertEqual(row['dt'], 71)
        self.assertEqual(row['dg'], 4)
        self.assertEqual(row['ml'], 1)
        self.assertEqual(len(row['p']), 3)

        row = deeds['700001DA']
        self.assertEqual(row['ty'], 'class')
        self.assertEqual(row['cl'], 'Lore-master')
        self.assertEqual(row['rg'], ['region:Eriador'])
        self.assertEqual(row['zn'], ['zone:The Trollshaws'])
        self.assertEqual(row['df'], 'lore')
        self.assertEqual(row['dt'], 9)
        self.assertEqual(row['dg'], 7)
        self.assertEqual(row['ml'], 39)
        self.assertEqual(row['l'], 44)

        row = deeds['70000E38']
        self.assertEqual(row['ty'], 'class')
        self.assertEqual(row['cl'], 'Burglar')
        self.assertNotIn('rg', row)
        self.assertNotIn('zn', row)
        self.assertNotIn('ar', row)
        self.assertNotIn('df', row)
        self.assertEqual(row['ml'], 10)

    def test_quest_anchor_cases(self):
        quests = self.records['en']['quests']
        row = quests['7000C71D']
        self.assertEqual(row['tp'], 'event')
        self.assertEqual(row['ev'], 'yule')
        self.assertEqual(row['ci'], 59)
        self.assertEqual(row['wi'], [1879098805])
        self.assertEqual(row['rg'], ['region:Eriador'])
        self.assertEqual(row['zn'], ['zone:The Shire'])
        self.assertEqual(row['ar'], ['area:The Shire:The Delving Fields'])
        self.assertNotIn('cl', row)
        self.assertNotIn('or', row)

        row = quests['70000033']
        self.assertEqual(row['tp'], 'class')
        self.assertEqual(row['cl'], ['Hunter'])
        self.assertEqual(row['vl'], 45)
        self.assertEqual(row['ci'], 37)
        self.assertNotIn('or', row)

        row = quests['7004137A']
        self.assertEqual(row['tp'], 'origin')
        self.assertEqual(row['or'], 'Beorning')
        self.assertEqual(row['ci'], 214)
        self.assertNotIn('cl', row)

    def test_new_fields_are_identical_in_all_locales_and_match_json(self):
        for locale in fmt.LOCALES:
            for kind in ('deeds', 'quests'):
                entries = {row['id']: row
                           for row in fmt.entries(self.catalogue, locale, kind)}
                records = self.records[locale][kind]
                self.assertEqual(set(entries), set(records))
                for ident, entry in entries.items():
                    record = records[ident]
                    family_fields = (fmt.DEED_STRUCTURE if kind == 'deeds'
                                     else fmt.QUEST_STRUCTURE)
                    for field, key in fmt.STRUCTURE_LUA.items():
                        if field not in family_fields:
                            continue
                        value = entry.get(field)
                        if isinstance(value, list):
                            if value:
                                self.assertEqual(record.get(key), value,
                                                 (locale, kind, ident, field))
                            else:
                                self.assertNotIn(key, record,
                                                 (locale, kind, ident, field))
                        elif value is not None:
                            self.assertEqual(record.get(key), value,
                                             (locale, kind, ident, field))
                        else:
                            self.assertNotIn(key, record,
                                             (locale, kind, ident, field))
                    if kind == 'deeds':
                        self.assertEqual(record.get('ml'), entry['min_level'], ident)
                        self.assertNotIn('vl', record)
                    else:
                        if 'min_level' in entry:
                            self.assertEqual(record.get('vl'), entry['min_level'], ident)
                        self.assertNotIn('ml', record)
            for kind in ('deeds', 'quests'):
                first = self.records['en'][kind]
                other = self.records[locale][kind]
                for ident in first:
                    for key in list(fmt.STRUCTURE_LUA.values()) + ['ml']:
                        self.assertEqual(first[ident].get(key), other[ident].get(key),
                                         (locale, kind, ident, key))

    def test_min_level_matches_the_client_field_for_every_deed(self):
        if not CLIENT_DEEDS.is_file():
            self.skipTest('client input snapshot not present')
        client = json.loads(CLIENT_DEEDS.read_text(encoding='utf-8'))
        by_id = {row['id']: row for row in self.catalogue['deeds']['en']}
        self.assertEqual(len(client), 5536)
        for raw in client:
            entry = by_id[raw['id']]
            self.assertEqual(entry['min_level'],
                             raw['properties']['Accomplishment_MinLevelToStart'],
                             raw['id'])


if __name__ == '__main__':
    unittest.main()
