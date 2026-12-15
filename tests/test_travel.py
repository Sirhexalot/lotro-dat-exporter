"""Travel: destinations, nodes, routes and NPCs against travels.xml."""
import json
import re
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import travel as travel_module

HERE = Path(__file__).resolve().parents[1]
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
DATA = Path.home() / 'Developer/Lotro/lotro-data'
RAW = DATA / 'travel-raw.json'
POSITIONS = DATA / 'did-positions-2026-11-03/positions.jsonl'


class TravelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not RAW.is_file() or not (LORE / 'travels.xml').is_file():
            raise unittest.SkipTest('travel raw dump or lore not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            travel_module.build(RAW, POSITIONS, DATA / 'factions.json',
                                work / 'travel.json')
            cls.data = json.loads((work / 'travel.json').read_text(encoding='utf-8'))
        cls.text = (LORE / 'travels.xml').read_text(encoding='utf-8')
        cls.inline = re.sub(r'<node id="\d+">.*?</node>', '', cls.text, flags=re.S)

    def test_destinations_match(self):
        expected = {m.group(1): {'name': m.group(2), 'swift': bool(m.group(4))}
                    for m in re.finditer(
                        r'<destination id="(\d+)" name="([^"]*)"( audit)?( swift="true")?/>',
                        self.text)}
        ours = {str(entry['id']): {'name': entry['name'].get('en') or '',
                                   'swift': entry['swift']}
                for entry in self.data['destinations'].values()}
        self.assertEqual(ours, expected)

    def test_nodes_and_prices_match(self):
        nodes = self.data['nodes']
        for block in re.finditer(r'<node id="(\d+)">(.*?)</node>', self.text, re.S):
            kid, inner = block.group(1), block.group(2)
            node = nodes[kid]
            main = re.search(r'<mainLocation id="(\d+)"', inner)
            if main:
                self.assertEqual(str(node['home']), main.group(1), kid)
            routes = {entry['id']: entry.get('cost') or 0
                      for entry in node['routes']}
            for attrs in re.findall(r'<route\b([^>]*?)/>', inner):
                values = dict(re.findall(r'(\w+)="([^"]*)"', attrs))
                rid = values.get('id')
                if rid:
                    self.assertEqual(routes.get(int(rid)),
                                     int(values.get('cost') or 0), '%s/%s' % (kid, rid))

    def test_route_fields_match(self):
        checked = 0
        for match in re.finditer(r'<route\b([^>]*)>(.*?)</route>', self.inline, re.S):
            values = dict(re.findall(r'(\w+)="([^"]*)"', match.group(1)))
            route = self.data['routes'].get(str(int(values['id'])))
            if route is None:
                continue
            checked += 1
            self.assertEqual(route['name'].get('en') or '', values.get('name', ''))
            self.assertEqual(str(route['destination']), values.get('destinationID', ''))
            self.assertEqual(route.get('mode') or '', values.get('mode', ''))
            self.assertEqual(str(route.get('min_level') or ''), values.get('minLevel', ''))
            self.assertEqual(route.get('required_quest') or '',
                             values.get('requiredQuest', ''))
            self.assertEqual(route.get('required_faction') or '',
                             values.get('requiredFaction', ''))
            self.assertEqual(route['segments'],
                             len(re.findall(r'<routeAction\b', match.group(2))))
        self.assertEqual(checked, 5319)

    def test_route_flags_come_from_the_destination(self):
        flags = {}
        for entry in self.data['routes'].values():
            destination = self.data['destinations'].get(str(entry['destination'])) or {}
            self.assertEqual(entry['swift'], destination.get('swift', False))
            self.assertIsInstance(entry['paper_items'], bool)
            flags.setdefault(entry['paper_items'], 0)
            flags[entry['paper_items']] += 1
        self.assertTrue(flags.get(True))
        self.assertTrue(flags.get(False))

    def test_npcs_and_positions(self):
        npcs = self.data['npcs']
        self.assertEqual(len(npcs), 449)
        # 431 counters stand at a travel pad; the rest have none, like in
        # Companion's own dump.
        placed = [entry for entry in npcs.values() if entry.get('positions')]
        self.assertEqual(len(placed), 431)


if __name__ == '__main__':
    unittest.main()
