import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from llb.catalogue.milestones import build


class MilestoneTests(unittest.TestCase):
    def test_positions_keep_layers_and_join_areas_by_region(self):
        milestone, camp, unknown = ('70000001', '70000002', '70000003')
        source = {'milestones': {
            milestone: {'properties': {'Milestone_TravelLink': 3, 'Name': {'texts': {
                'de': 'Markstein[m]', 'en': 'Milestone', 'fr': 'Pierre de retour'}}}},
            camp: {'properties': {'Milestone_TravelLink': 12}},
            unknown: {'properties': {'Milestone_TravelLink': 42}},
        }}
        base = {'did': milestone, 'region': 1, 'instance': 0, 'layer': 0,
                'block_x': 10, 'block_y': 20, 'cell': '00000000',
                'latitude': -30.5, 'longitude': -40.5}
        locations = [
            base, dict(base, layer=9), dict(base, did=camp, region=2),
            dict(base, did=unknown, block_y=21), dict(base, did='70000004'),
        ]
        blocks = {'regions': {'1': {'10,20': 111}, '2': {'10,20': 222}}}
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'raw.json').write_text(json.dumps(source), encoding='utf-8')
            (root / 'areas.json').write_text(json.dumps(blocks), encoding='utf-8')
            (root / 'positions.jsonl').write_text(
                '\n'.join(map(json.dumps, locations)), encoding='utf-8')
            output = root / 'milestones.json'
            result = build(root / 'raw.json', root / 'positions.jsonl',
                           root / 'areas.json', output)
            self.assertEqual(json.loads(output.read_text(encoding='utf-8')), result)

        self.assertEqual(result['count'], 3)
        self.assertEqual(result['position_counts'],
                         {'milestone': 2, 'camp_site': 1, 'unknown': 1, 'layered': 1})
        markstone, camp_site, other = result['milestones']
        self.assertEqual(markstone['id'], int(milestone, 16))
        self.assertEqual(markstone['name']['de'], 'Markstein')
        self.assertEqual([point['layer'] for point in markstone['positions']], [0, 9])
        self.assertEqual([point['area_id'] for point in markstone['positions']], [111, 111])
        self.assertEqual(camp_site['positions'][0]['area_id'], 222)
        self.assertNotIn('area_id', other['positions'][0])
        self.assertEqual((other['kind'], other['travel_link']), ('unknown', 42))
