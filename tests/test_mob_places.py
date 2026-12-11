"""Mob placements: every recorded position of a creature reaches the catalogue."""
import json
import unittest
from pathlib import Path

MOBS = Path.home() / '.cache/llb-catalogue/mobs.json'


class MobPlacesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not MOBS.is_file():
            raise unittest.SkipTest('mobs.json not built')
        cls.payload = json.loads(MOBS.read_text(encoding='utf-8'))

    def test_counts(self):
        counts = self.payload['counts']
        self.assertEqual(counts['mobs'], 20838)
        self.assertGreater(counts['with_places'], 17000)
        self.assertGreater(counts['places'], 200000)

    def test_a_place_carries_its_position_and_area(self):
        for entry in self.payload['mobs'].values():
            if not entry.get('places'):
                continue
            place = entry['places'][0]
            self.assertIn('region', place)
            self.assertIn('longitude', place)
            self.assertIn('latitude', place)
            self.assertIn('layer', place)
            return
        self.fail('no mob with a placement')

    def test_unplaced_mobs_keep_no_empty_list(self):
        for entry in self.payload['mobs'].values():
            if 'places' in entry:
                self.assertTrue(entry['places'])


if __name__ == '__main__':
    unittest.main()
