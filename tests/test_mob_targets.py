"""Mob target lists are a projection of the catalogue's targets edges."""
import json
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import mob_targets


class MobTargetsTest(unittest.TestCase):
    def test_quests_and_deeds_come_from_targets_edges_only(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            mobs = {'count': 2, 'counts': {'mobs': 2}, 'mobs': {
                '70000001': {'name': {'en': 'Hit'}},
                '70000002': {'name': {'en': 'Untouched'}},
            }}
            edges = {'kind': 'edges', 'edges': [
                {'from': {'type': 'quest', 'id': '700000B2'},
                 'to': {'type': 'mob', 'id': '70000001'},
                 'kind': 'targets', 'attributes': {'objective': 1}},
                {'from': {'type': 'quest', 'id': '700000A1'},
                 'to': {'type': 'mob', 'id': '70000001'},
                 'kind': 'targets', 'attributes': {'objective': 0}},
                {'from': {'type': 'deed', 'id': '700000D2'},
                 'to': {'type': 'mob', 'id': '70000001'},
                 'kind': 'targets', 'attributes': {'objective': 0}},
                {'from': {'type': 'deed', 'id': '700000D1'},
                 'to': {'type': 'mob', 'id': '70000001'},
                 'kind': 'targets', 'attributes': {'objective': 1}},
                {'from': {'type': 'quest', 'id': '700000C1'},
                 'to': {'type': 'mob', 'id': '70000001'},
                 'kind': 'reward', 'attributes': {}},
                {'from': {'type': 'deed', 'id': '700000E1'},
                 'to': {'type': 'mob', 'id': '70000002'},
                 'kind': 'counts', 'attributes': {}},
                {'from': {'type': 'quest', 'id': '700000F1'},
                 'to': {'type': 'mob', 'id': '70000099'},
                 'kind': 'targets', 'attributes': {}},
            ]}
            (work / 'mobs.json').write_text(json.dumps(mobs), encoding='utf-8')
            (work / 'edges-en.json').write_text(json.dumps(edges), encoding='utf-8')
            result = mob_targets.build(work / 'mobs.json', work / 'edges-en.json')
            again = mob_targets.build(work / 'mobs.json', work / 'edges-en.json')
        hit = result['mobs']['70000001']
        self.assertEqual(hit['quests'], ['700000A1', '700000B2'])
        self.assertEqual(hit['deeds'], ['700000D1', '700000D2'])
        untouched = result['mobs']['70000002']
        self.assertNotIn('quests', untouched)
        self.assertNotIn('deeds', untouched)
        self.assertEqual(result['count'], 2)
        self.assertEqual(result['counts']['with_targets'], 1)
        self.assertEqual(result['counts']['with_quests'], 1)
        self.assertEqual(result['counts']['with_deeds'], 1)
        self.assertEqual(result['counts']['quest_links'], 2)
        self.assertEqual(result['counts']['deed_links'], 2)
        self.assertEqual(again['mobs'], result['mobs'])


if __name__ == '__main__':
    unittest.main()
