"""Landmark records: names, targets and the pin, at parity with the website."""
import json
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import landmarks

EXPORT = Path.home() / 'Developer/Lotro/lotro-data/full-dat-en-de-fr-2026-11-03'
POSITIONS = Path.home() / 'Developer/Lotro/lotro-data/did-positions-2026-11-03/positions.jsonl'
MAPS = Path.home() / 'Developer/Lotro/lotro-data/map-definitions.json'


class LandmarkBuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (EXPORT / 'landmarks.json').is_file() or not POSITIONS.is_file():
            raise unittest.SkipTest('DAT export or positions not present')
        with tempfile.TemporaryDirectory() as folder:
            payload = landmarks.build(EXPORT, POSITIONS, MAPS, folder)
        cls.payload = payload
        cls.pages = payload['landmarks']

    def test_counts_match_the_website_build(self):
        counts = self.payload['counts']
        self.assertEqual(self.payload['count'], 2809)
        self.assertEqual(counts['with_map'], 2505)
        self.assertEqual(counts['with_target'], 1874)
        self.assertEqual(counts['without_place'], 48)

    def test_a_named_landmark_keeps_name_and_pin(self):
        page = self.pages['70000617']
        self.assertEqual(page['name']['en'], "Goldberry's Spring")
        self.assertEqual(page['map'], 268441569)
        self.assertAlmostEqual(page['x'], 45.2)
        self.assertAlmostEqual(page['y'], 19.32)

    def test_a_room_gets_no_world_map(self):
        """The client's landblock says "inside"; no frame is invented."""
        page = self.pages['7000007C']
        self.assertEqual(page['name']['en'], "Thorin's Hall - The Great Hall")
        self.assertIsNone(page.get('map'))
        self.assertNotIn('x', page)

    def test_targets_come_from_the_location_export(self):
        page = next(page for page in self.pages.values() if page['targets'])
        self.assertTrue(page['targets'])
        self.assertTrue(all(len(ident) == 8 for ident in page['targets']))

    def test_every_placement_is_kept(self):
        counts = self.payload['counts']
        self.assertEqual(counts['placements'], 6000)
        self.assertEqual(counts['with_placements'], 2761)
        page = self.pages['7002F042']
        self.assertEqual(page['placements'][0]['region'], 2)
        self.assertEqual(page['placements'][0]['block_x'], 96)
        self.assertEqual(page['placements'][0]['latitude'], -41.71445)

    def test_map_note_discoverable_is_a_named_enum_not_a_flag(self):
        raw = json.loads((EXPORT / 'landmarks.json').read_text(encoding='utf-8'))
        present = [entry for entry in raw
                   if 'MapNote_Discoverable' in (entry.get('properties') or {})]
        values = [entry['properties']['MapNote_Discoverable'] for entry in present]
        nonzero = [value for value in values if value]
        self.assertEqual(len(present), 2807)
        self.assertEqual(len(nonzero), 2473)
        self.assertEqual(len(set(nonzero)), 2473)
        self.assertEqual((min(nonzero), max(nonzero)), (1, 2677))
        # The property is the client's enum 587202671 (MapNoteDiscoverable),
        # not a boolean: the raw code and its Discoverable_lm_* key are
        # published, 0 (Invalid) and absent stay out, no `discoverable` flag.
        with_code = [page for page in self.pages.values()
                     if 'map_note_discoverable' in page]
        self.assertEqual(len(with_code), 2473)
        self.assertEqual(self.payload['counts']['with_map_note_discoverable'], 2473)
        for page in with_code:
            self.assertGreater(page['map_note_discoverable'], 0)
            self.assertTrue(page['map_note_discoverable_key'].startswith('Discoverable_lm_'))
        self.assertEqual(self.pages['70055AD8']['map_note_discoverable'], 1789)
        self.assertEqual(self.pages['70055AD8']['map_note_discoverable_key'],
                         'Discoverable_lm_breeland_wildwoods_switchstate_fields_west')
        self.assertEqual(self.pages['7000007C'].get('map_note_discoverable'), None)
        for page in self.pages.values():
            self.assertNotIn('discoverable', page)


if __name__ == '__main__':
    unittest.main()
