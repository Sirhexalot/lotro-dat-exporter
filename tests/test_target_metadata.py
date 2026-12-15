"""Target points carry the client location fields in JSON, not in Lua."""
import unittest

from llb.catalogue.format import detail_to_json, detail_to_lua


class TargetMetadataTest(unittest.TestCase):
    def test_location_fields_are_json_only(self):
        core = {'id': '70000003', 'name': 'Example', 'l': 1, 'p': [],
                'd': '', 's': [], 't': [{
                    'gm': 268437678, 'lat': -34.26664, 'lon': -75.14015,
                    'step': '1', 'objective_index': 1, 'condition_index': 0,
                    'target_id': '70000002', 'cell': '00000002',
                    'block_x': 89, 'block_y': 113, 'local_x': 91.9,
                    'local_y': -53.3, 'local_z': -26.2}]}
        detail = detail_to_json(core, core, 'quests')
        target = detail['targets'][0]
        self.assertEqual(target['objective_index'], 1)
        self.assertEqual(target['condition_index'], 0)
        self.assertEqual(target['target_id'], '70000002')
        self.assertEqual(target['cell'], '00000002')
        self.assertEqual(target['block_x'], 89)
        self.assertEqual(target['local_x'], 91.9)
        lua = detail_to_lua(detail)['t'][0]
        self.assertEqual(lua, {'gm': 268437678, 'lat': -34.26664,
                               'lon': -75.14015, 'step': '1'})


if __name__ == '__main__':
    unittest.main()
