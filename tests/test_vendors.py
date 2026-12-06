"""The neutral vendor file: counts, one known vendor, lossless places."""
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from llb.catalogue import places as place_resolution
from llb.catalogue import vendors

CATALOGUE = Path.home() / '.cache/llb-catalogue'
ITEMS = CATALOGUE / 'items.json'


class VendorCatalogueTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        needed = (vendors.DEFAULT_VENDOR_ITEMS, vendors.DEFAULT_POSITIONS, vendors.DEFAULT_NPCS,
                  vendors.DEFAULT_BARTERS, ITEMS)
        missing = [str(path) for path in needed if not path.is_file()]
        if missing:
            raise unittest.SkipTest('vendor inputs not present: %s' % ', '.join(missing))
        cls._folder = tempfile.TemporaryDirectory()
        vendors.write(vendors.build(Path(cls._folder.name), items=ITEMS), cls._folder.name)
        cls.written = json.loads((Path(cls._folder.name) / 'vendors.json').read_text(encoding='utf-8'))
        cls.vendors = cls.written['vendors']

    @classmethod
    def tearDownClass(cls):
        cls._folder.cleanup()

    def test_counts(self):
        self.assertEqual(self.written['kind'], 'vendors')
        self.assertEqual(self.written['count'], 2293)
        self.assertEqual(self.written['count'], len(self.vendors))
        self.assertEqual(Counter(row['type'] for row in self.vendors.values()),
                         Counter({'vendor': 1199, 'barter': 825, 'both': 269}))
        barter = self.written['barter']
        self.assertEqual(len(barter['vendors']), 1097)
        self.assertEqual(len(barter['profiles']), 3470)
        self.assertEqual(sum(len(profile['offers']) for profile in barter['profiles'].values()),
                         42612)
        self.assertEqual(barter['source'], 'barters.xml')

    def test_a_known_vendor(self):
        vendor = self.vendors['70000002']
        self.assertEqual(vendor['name'], {'de': 'Karlo Schwarzhain', 'en': 'Carlo Blagrove',
                                          'fr': 'Carlo Noirbosquet'})
        self.assertEqual(vendor['type'], 'vendor')
        self.assertEqual(len(vendor['stock']), 125)
        self.assertEqual(vendor['stock'], sorted(vendor['stock']))
        self.assertIn('7000065F', vendor['stock'])
        self.assertEqual(len(vendor['places']), 1)
        place = vendor['places'][0]
        # A room: the landblock names it, and it is on no world map.
        self.assertEqual(place['place']['en'], 'The Bird and Baby Inn')
        self.assertIsNone(place['map_id'])
        self.assertNotIn('region', place)
        self.assertTrue(place['room_picture'].endswith('.png'))
        self.assertEqual(place['chain'][-1]['name']['en'], 'The Shire')

    def test_a_known_barter_vendor(self):
        vendor = self.vendors['70000EC7']
        self.assertEqual(vendor['type'], 'barter')
        self.assertEqual(vendor['name'], {'de': 'David Mühlmann', 'en': 'Darren Mills',
                                          'fr': 'Darren Moulins'})
        # No localized occupation in the client: empty, not English.
        self.assertEqual(vendor['title'], {'de': '', 'en': '', 'fr': ''})
        profiles = self.written['barter']['profiles']
        profile_ids = self.written['barter']['vendors']['70000EC7']
        self.assertTrue(profile_ids)
        self.assertIn(profile_ids[0], profiles)
        offers = profiles[profile_ids[0]]['offers']
        self.assertTrue(offers)
        self.assertTrue(any(goods for _, goods in offers[0]['receive']))

    def test_export_source_keeps_barterer_texts(self):
        export = Path.home() / '.cache/llb-catalogue/barter-raw.json'
        if not export.is_file():
            self.skipTest('client barter export not present')
        with tempfile.TemporaryDirectory() as folder:
            data = vendors.build(Path(folder), items=ITEMS, barter_export=export)
        barter = data['barter']
        self.assertEqual(barter['source'], 'barter-raw.json')
        # A barter-only vendor without a catalogue page keeps its label.
        texts = barter['vendor_texts']['7000D5BC']
        self.assertEqual(texts['name']['en'], 'Alwuld')
        self.assertEqual(texts['title']['en'], 'Class Items and Sundries')
        # The occupation title from the barter record fills a vendor the NPC
        # export does not list.
        self.assertEqual(data['vendors']['700215DA']['title']['en'], 'Classic')

    def test_places_round_trip(self):
        for ident, vendor in self.vendors.items():
            for place in vendor['places']:
                self.assertEqual(vendors.place_to_catalogue(vendors.place_to_source(place)),
                                 place, 'place lost in vendor %s' % ident)

    def test_places_have_no_invented_names(self):
        places = [place for vendor in self.vendors.values() for place in vendor['places']]
        self.assertEqual(len(places), 4298)
        unnamed = [place for place in places if 'place' not in place]
        # "Unexplored Territory" names nothing and stays without a name.
        self.assertEqual(len(unnamed), 115)
        for place in places:
            for names in [place.get('place')] + [part['name'] for part in place.get('chain') or []]:
                if names is None:
                    continue
                self.assertTrue(any(names.values()), 'empty name dict stored')
                self.assertTrue(all(isinstance(value, str) for value in names.values()))

    def test_test_hub_is_dropped(self):
        # The client ids the place resolution marks: Eyes and Guard Tavern
        # (area and rooms), "Test" and "Mount Test Area".
        for ident in (1879140598, 1879087594, 1879063920, 1879224060):
            self.assertIn(ident, place_resolution.TEST_PLACES)
        place = {'ort': {'en': ''}, 'testort': True}
        # A QA NPC disappears with its only tavern place; a copy of a real NPC
        # keeps its page and loses the place.
        self.assertEqual(vendors.without_test_places(
            {'7003E002': {'places': [place]}}), {})
        kept = vendors.without_test_places({'70071EA1': {'places': [place]}})
        self.assertEqual(kept['70071EA1']['places'], [])
        kept = vendors.without_test_places({'7000BF4F': {'places': [place,
                                                                  {'ort': {'en': 'Glân Vraig'}}]}})
        self.assertEqual([spot['ort']['en'] for spot in kept['7000BF4F']['places']],
                         ['Glân Vraig'])
        self.assertIn('70000001', vendors.without_test_places({'70000001': {'places': []}}))


if __name__ == '__main__':
    unittest.main()
