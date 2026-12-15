"""Birds: 470 hobby bird records built from the raw hobby export.

The unit fixture covers the discriminator (only positive bird types are birds;
fishing catches stay out), the localized Description label variants, the
Elvish name with its gloss, the ItemQuality enum, icons, hobby profile areas
and the item-catalogue identity. The live checks guard the real 09.12.2026
client numbers.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import birds

ROOT = Path(__file__).resolve().parents[1]
DATA = Path.home() / 'Developer/Lotro/lotro-data'
CACHE = Path.home() / '.cache' / 'llb-catalogue'
RAW = DATA / 'hobbies-raw.json'
ITEMS = CACHE / 'items.json'
HOBBIES = CACHE / 'hobbies.json'
CATALOGUE = CACHE / 'catalogue.json'
ENUMS = DATA / 'enums/enum-names.json'
LANGS = ('de', 'en', 'fr')


def text(value, **texts):
    return {'value': value, 'texts': {language: texts.get(language, value)
                                      for language in LANGS}}


def bird_record(name, bird_type, quality, elvish, description, bird_call=704702735):
    return {'id': '', 'class_index': 796, 'properties': {
        'Name': name,
        'Description': description,
        'Hobby_Birding_ElvishName': elvish,
        'Hobby_Birding_BirdType': bird_type,
        'Hobby_Birding_BirdCall': bird_call,
        'Item_Quality': quality,
        'Hobby_Reward_Icon': 1092960288,
        'Hobby_Reward_Icon_Large': 1092961425,
        'Icon_Layer_ImageDID': 1092960288,
        'Icon_Layer_BackgroundDID': 1090531524,
    }}


def write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')


class BirdBuildTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        jackdaw = bird_record(
            {'value': 'Jackdaw[e]', 'texts': {
                'de': 'Dohle[fn]', 'en': 'Jackdaw[e]', 'fr': 'Jacquot[mn]'}},
            106, 5,
            {'value': 'Migorch celebrach',
             'texts': {'de': 'Migorch celebrach\\n(Kleine Silberschalkrähe)',
                       'en': 'Migorch celebrach\\n(Silver-shawled little crow)',
                       'fr': 'Migorch celebrach\\n(Petite corneille aux ailes argentées)'}},
            {'value': 'Class: Tree',
             'texts': {
                 'de': 'Klasse: Baum\\nUnterklasse: Sitzend\\nGattung: Krähen\\n'
                       'Fundort: Breeland und Einsame Lande\\n'
                       'Lebensräume: Felder, Wälder, Dörfer',
                 'en': 'Class: Tree\\nSubclass: Perching\\nType: Crow\\n'
                       'Found in: Bree-land and the Lone-lands\\n'
                       'Habitats: Fields, woods, villages',
                 'fr': 'Classe\xa0: sylvestre\\nSous-classe\xa0: percheur\\n'
                       'Type\xa0: corbeau\\nEmplacement\xa0: Pays de Bree et Terres Solitaires\\n'
                       'Habitat\xa0: champs, bois, villages'}})
        # A second bird with the German alias labels and a French note without
        # a subclass value, plus a second language variant of the Elvish name.
        skylark = bird_record(
            {'value': 'Skylark[e]', 'texts': {
                'de': 'Feldlerche', 'en': 'Skylark[e]', 'fr': 'Alouette[fv]'}},
            107, 4,
            {'value': 'Amrent-e-barth',
             'texts': {'de': 'Amrent-e-barth\\n(Lerche von den Feldern)',
                       'en': 'Amrent-e-barth\\n(Lark of the field)',
                       'fr': 'Amrent-e-barth\\n(Alouette des champs)'}},
            {'value': 'Class: Tree',
             'texts': {
                 'de': 'Klasse: Baum\\nUnterklasse: Sitzend\\nFamilie: Lerchen\\n'
                       'Fundorte: Breeland\\nLebensraum: Grasland, Moore',
                 'en': 'Class: Tree\\nSubclass: Perching\\nType: Lark\\n'
                       'Found in: Bree-land\\nHabitats: Grassland, moors',
                 'fr': 'Classe\xa0: sylvestre\\nSous-classe\xa0: \\nType\xa0: alouette\\n'
                       'Emplacement\xa0: Pays de Bree\\nHabitat\xa0: prairies'}},
            bird_call=704702670)
        fish = bird_record(
            text('Minnow[e]'), 0, 5, text(''),
            text('A small, silvery fish.'), bird_call=0)
        self.raw = self.root / 'hobbies-raw.json'
        write(self.raw, {'schema': 1, 'kind': 'hobbies-raw', 'items': {
            '7006B434': dict(jackdaw, id='7006B434'),
            '7006B436': dict(skylark, id='7006B436'),
            '7006B000': dict(fish, id='7006B000'),
        }})
        write(self.root / 'items.json', {'items': {
            '7006B434': {'name': {'de': 'Dohle[fn]', 'en': 'Jackdaw[e]', 'fr': 'Jacquot[mn]'}},
            '7006B436': {'name': {'de': 'Feldlerche', 'en': 'Skylark[e]', 'fr': 'Alouette[fv]'}},
            '7006B000': {'name': {'de': 'Elritze[e]', 'en': 'Minnow[e]', 'fr': 'Vairon[m]'}},
        }})
        write(self.root / 'enums/enum-names.json', {
            'ItemQuality': {
                '2': {'de': 'Rar', 'en': 'Rare', 'fr': 'Rare'},
                '4': {'de': 'Ungewöhnlich', 'en': 'Uncommon', 'fr': 'Peu commun'},
                '5': {'de': 'Allgemein', 'en': 'Common', 'fr': 'Commun'},
            },
            'HobbyBirdType': {
                '106': {'de': 'jackdaw', 'en': 'jackdaw', 'fr': 'jackdaw'},
                '107': {'de': 'skylark', 'en': 'skylark', 'fr': 'skylark'},
            },
        })
        write(self.root / 'catalogue.json', {'area_tree': [
            {'key': 'zone:Bree-land', 'labels': {
                'de': 'Breeland', 'en': 'Bree-land', 'fr': 'Pays de Bree'}},
            {'key': 'zone:The Lone-lands', 'labels': {
                'de': 'Die Einsamen Lande', 'en': 'The Lone-lands',
                'fr': 'Les Terres Solitaires'}},
        ]})
        write(self.root / 'hobbies.json', {
            'hobbies': {'7006B1F4': {'id': 1879481844, 'key': 'birding',
                                     'name': {'de': 'Vogelbeobachtung', 'en': 'Birding',
                                              'fr': 'Ornithologie'}}},
            'item_sources': {
                '7006B434': {'regions': [
                    {'hobby': 'birding', 'area': 1879049792,
                     'names': {'de': 'Breeland', 'en': 'Bree-land', 'fr': 'Pays de Bree'},
                     'min': 1, 'max': 250, 'weight': 4,
                     'catalogue_area': {'en': 'Bree-land', 'de': 'Breeland',
                                        'fr': 'Pays de Bree'}},
                    {'hobby': 'birding', 'area': 1879062345,
                     'names': {'de': 'Die Einsamen Lande', 'en': 'The Lone-lands',
                               'fr': 'Les Terres Solitaires'},
                     'min': 1, 'max': 250, 'weight': 4,
                     'catalogue_area': {'en': 'The Lone-lands', 'de': 'Die Einsamen Lande',
                                        'fr': 'Les Terres Solitaires'}}]},
                '7006B436': {'regions': [
                    {'hobby': 'birding', 'area': 1879049792,
                     'names': {'de': 'Breeland', 'en': 'Bree-land', 'fr': 'Pays de Bree'},
                     'min': 5, 'max': 200, 'weight': 2,
                     'catalogue_area': {'en': 'Bree-land', 'de': 'Breeland',
                                        'fr': 'Pays de Bree'}}]},
            }})
        self.payload = birds.build(self.raw, self.root / 'items.json',
                                   self.root / 'hobbies.json',
                                   self.root / 'catalogue.json',
                                   self.root / 'enums/enum-names.json')

    def tearDown(self):
        self.folder.cleanup()

    def test_only_positive_bird_types_are_birds(self):
        self.assertEqual(sorted(self.payload['birds']), ['7006B434', '7006B436'])
        self.assertEqual(self.payload['counts']['birds'], 2)
        self.assertNotIn('7006B000', self.payload['birds'])

    def test_names_elvish_and_description_fields(self):
        row = self.payload['birds']['7006B434']
        self.assertEqual(row['name'], {'de': 'Dohle', 'en': 'Jackdaw', 'fr': 'Jacquot'})
        self.assertEqual(row['elvish_name'], {
            'de': 'Migorch celebrach', 'en': 'Migorch celebrach',
            'fr': 'Migorch celebrach'})
        self.assertEqual(row['elvish_gloss']['en'], 'Silver-shawled little crow')
        self.assertEqual(row['class'], {'de': 'Baum', 'en': 'Tree', 'fr': 'sylvestre'})
        self.assertEqual(row['subclass']['en'], 'Perching')
        self.assertEqual(row['type']['de'], 'Krähen')
        self.assertEqual(row['found_in']['fr'], 'Pays de Bree et Terres Solitaires')
        self.assertEqual(row['habitats']['en'], 'Fields, woods, villages')
        self.assertEqual(row['description']['en'].splitlines()[0], 'Class: Tree')

    def test_german_aliases_and_missing_french_subclass(self):
        row = self.payload['birds']['7006B436']
        self.assertEqual(row['type']['de'], 'Lerchen')
        self.assertEqual(row['found_in']['de'], 'Breeland')
        self.assertEqual(row['habitats']['de'], 'Grasland, Moore')
        self.assertEqual(row['subclass'], {'de': 'Sitzend', 'en': 'Perching'})
        self.assertNotIn('fr', row['subclass'])

    def test_quality_icons_type_and_item_relation(self):
        row = self.payload['birds']['7006B434']
        self.assertEqual(row['quality'], {
            'code': 5, 'key': 'COMMON',
            'label': {'de': 'Allgemein', 'en': 'Common', 'fr': 'Commun'}})
        self.assertEqual((row['bird_type'], row['bird_call']),
                         (106, 704702735))
        self.assertEqual(row['bird_type_label'], 'jackdaw')
        self.assertEqual((row['icon'], row['icon_large'], row['icon_background']),
                         (1092960288, 1092961425, 1090531524))
        self.assertEqual(row['item_id'], row['id'])
        self.assertEqual(self.payload['counts']['items_in_catalogue'], 2)

    def test_hobby_and_areas_are_joined_from_profile_rows(self):
        row = self.payload['birds']['7006B434']
        self.assertEqual((row['hobby'], row['hobby_id']), ('birding', '7006B1F4'))
        self.assertEqual(len(row['areas']), 2)
        self.assertEqual(row['areas'][0]['area_key'], 'zone:Bree-land')
        self.assertEqual(row['areas'][1]['area_key'], 'zone:The Lone-lands')
        self.assertEqual(row['areas'][0]['min_proficiency'], 1)
        self.assertEqual(row['areas'][0]['weight'], 4)
        self.assertEqual(self.payload['counts']['areas_matched'], 3)


class BirdLiveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not RAW.is_file() or not ITEMS.is_file() or not HOBBIES.is_file() \
                or not CATALOGUE.is_file() or not ENUMS.is_file():
            raise unittest.SkipTest('bird inputs not present')
        cls.payload = birds.build(RAW, ITEMS, HOBBIES, CATALOGUE, ENUMS)

    def test_all_470_birds(self):
        counts = self.payload['counts']
        self.assertEqual(counts['birds'], 470)
        self.assertEqual(counts['with_name'], 470)
        self.assertEqual(counts['with_elvish_name'], 470)
        self.assertEqual(counts['with_bird_type_label'], 470)
        self.assertEqual(counts['with_bird_call'], 470)
        self.assertEqual(counts['with_hobby'], 470)
        self.assertEqual(counts['with_areas'], 470)
        self.assertEqual(counts['items_in_catalogue'], 470)
        self.assertEqual(counts['areas_matched'], 576)
        self.assertEqual(counts['quality_counts'], {
            'COMMON': 107, 'RARE': 99, 'UNCOMMON': 231, 'INCOMPARABLE': 33})

    def test_codes_and_area_links(self):
        rows = self.payload['birds'].values()
        self.assertEqual(len({row['bird_type'] for row in rows}), 470)
        self.assertEqual(len({row['bird_type_label'] for row in rows}), 470)
        self.assertEqual(len({row['bird_call'] for row in rows}), 65)
        for row in rows:
            self.assertTrue(row['icon'])
            self.assertTrue(row['icon_large'])
            self.assertTrue(row['icon_background'])
            self.assertTrue(row['areas'])
            for area in row['areas']:
                self.assertTrue(area.get('area_key'), area)
        jackdaw = self.payload['birds']['7006B434']
        self.assertEqual(jackdaw['name']['en'], 'Jackdaw')
        self.assertEqual(jackdaw['bird_type_label'], 'jackdaw')
        self.assertEqual(jackdaw['quality']['key'], 'COMMON')
        self.assertEqual(sorted(a['area_key'] for a in jackdaw['areas']),
                         ['zone:Bree-land', 'zone:The Lone-lands'])


if __name__ == '__main__':
    unittest.main()
