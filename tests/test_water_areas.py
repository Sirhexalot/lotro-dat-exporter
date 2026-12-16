"""Check the DAT pairing and the boundary between evidence and renderable masks."""
import copy
import struct
import unittest

from llb.catalogue.water_areas import build
from llb.dat.terrain_surface import LEVEL_TABLE, matched_heights, patch_id, read_levels


class TerrainPatchTest(unittest.TestCase):
    def test_patch_preserves_duplicate_tags_and_matches_the_transposed_block(self):
        x, y = 95, 137
        did = patch_id(x, y)
        patch = bytearray(LEVEL_TABLE + 15)
        struct.pack_into('<II', patch, 0, did, 9 * 1089)
        struct.pack_into('<BBfBf', patch, LEVEL_TABLE, 2, 22, 309.5, 22, 337.25)
        values = list(range(1089))
        height_did = 0x80010000 | x << 8 | y
        height = struct.pack('<IIII1089H', height_did, 1, 0, 1089, *values)
        start = 8 + (x % 3 * 3 + y % 3) * 1089 * 5
        for j in range(33):
            for i in range(33):
                struct.pack_into('<H', patch, start + (j * 33 + i) * 5, values[i * 33 + j])
        self.assertEqual(read_levels(patch, did), [(22, 309.5), (22, 337.25)])
        self.assertEqual(matched_heights(Archive(height_did, height), patch, x, y),
                         (height_did, values))
        patch[start] ^= 1
        with self.assertRaisesRegex(ValueError, 'Height mismatch'):
            matched_heights(Archive(height_did, height), patch, x, y)


class Archive:
    def __init__(self, did, record):
        self.records = {did: record}

    def read(self, did):
        return self.records.get(did)


class WaterCatalogueTest(unittest.TestCase):
    def setUp(self):
        self.row = {'id': 'r1-pond', 'region': 1, 'water_height': 337.25,
                    'confidence': 'candidate', 'outline_status': 'unresolved',
                    'source': {'level_tag': 22, 'records': [{'id': '80515D87',
                                                            'pairs': [[22, 337.25]]}],
                               'height_records': {'137_95': '80015F89'},
                               'matching_samples_per_block': 1089}}
        self.raw = {'schema': 1, 'kind': 'water-areas-raw', 'region': 1, 'count': 1,
                    'resolution': 200, 'radar_version': 'specimen', 'height_blocks': 1,
                    'radar_blocks': 1, 'water_areas': [self.row]}
        self.block = {'patch_id': '80515D87', 'height_record_id': '80015F89',
                      'wet_pixels': 3, 'runs': [[2, 1], [199, 2]]}

    def test_unresolved_metadata_survives_without_a_renderable_mask(self):
        self.assertNotIn('blocks', build(self.raw)['water_areas']['r1-pond'])
        self.row['blocks'] = {'137_95': self.block}
        with self.assertRaisesRegex(ValueError, 'unresolved water'):
            build(self.raw)

    def test_reviewed_runs_require_valid_nonoverlapping_intervals_and_provenance(self):
        self.row.update(confidence='supported', outline_status='partial',
                        blocks={'137_95': self.block})
        self.assertEqual(build(self.raw)['water_areas']['r1-pond'], self.row)
        faulty = copy.deepcopy(self.raw)
        faulty['water_areas'][0]['blocks']['137_95']['runs'] = [[2, 2], [3, 1]]
        with self.assertRaisesRegex(ValueError, 'invalid mask runs'):
            build(faulty)
        self.row['withheld_blocks'] = ['137_95']
        with self.assertRaisesRegex(ValueError, 'reviewed extent'):
            build(self.raw)
