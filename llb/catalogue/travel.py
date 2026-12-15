"""Travel network as the site's travel builder reads it.

`travel-raw.json` carries the client's nodes, destinations, routes, actions and
travel NPCs. This module writes the same shape as Companion's `travels.xml`:
destinations with their swift flag, nodes with their home locations and the
routes they sell, and one record per route with destination, mode, cost,
requirements and the number of segments.

    python3 -m llb.catalogue.travel \
        --source ~/.cache/llb-travel-raw/travel-raw.json \
        --positions ../did-positions/positions.jsonl \
        --factions ../lotro-data/factions.json \
        --output ../lotro-data/travel.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from .. import __version__

SCHEMA = 1
QUEST_STATUS = {805306368: 'COMPLETED', 268435456: 'UNDERWAY',
                268435457: 'UNDERWAY1'}
TRAVEL_MODES = {1879159548: 'BOAT', 1879137174: 'GOAT', 1879106525: 'HORSE',
                1879108779: 'SHAGGY', 1879444821: 'ELK', 1879417911: 'BOAR',
                1879522335: 'ORYX', 1879495383: 'OTHER'}


def text(value):
    if not isinstance(value, dict):
        return ''
    texts = value.get('texts') or {}
    return (texts.get('en') or value.get('value') or '').strip()


def remove_marks(text):
    if text is None or '[' not in text:
        return text
    while True:
        start = text.find('[')
        if start == -1:
            return text
        end = text.find(']', start + 1)
        text = text[:start] if end == -1 else text[:start] + text[end + 1:]
        text = text.strip()


def localised(value):
    if not isinstance(value, dict):
        return {}
    texts = value.get('texts') or {}
    return {lang: remove_marks((texts.get(lang) or '').strip()) or None
            for lang in ('de', 'en', 'fr')}


def build(source, positions_path, factions_path, output, landblocks_path=None):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    blocks = {}
    if landblocks_path and Path(landblocks_path).is_file():
        blocks = json.loads(Path(landblocks_path).read_text(encoding='utf-8'))['regions']

    def area_of(region, block_x, block_y):
        region_blocks = blocks.get(str(region))
        if not region_blocks or block_x is None or block_y is None:
            return None
        return region_blocks.get('%d,%d' % (int(block_x), int(block_y)))
    factions = {}
    if factions_path and Path(factions_path).is_file():
        for entry in json.loads(Path(factions_path).read_text(encoding='utf-8'))['factions'].values():
            factions[str(entry['id'])] = entry['name'].get('en') or ''

    destinations = {}
    destination_flags = {}
    for ident, row in raw['destinations'].items():
        properties = row.get('properties') or {}
        name = properties.get('TravelDisplayName') or {}
        key = str(int(ident, 16))
        swift = bool(properties.get('TravelDestinationIsSwiftTravel'))
        paper_items = bool(properties.get('TravelDestinationAllowPaperItems'))
        destinations[key] = {
            'id': int(ident, 16),
            'name': localised(name),
            'swift': swift,
        }
        destination_flags[key] = {'swift': swift, 'paper_items': paper_items}

    nodes = {}
    prices = {}
    sold = {}
    for ident, row in raw['nodes'].items():
        properties = row.get('properties') or {}
        home = properties.get('TravelHomeLocation')
        locations = [int(value) for value in properties.get('TravelHomeLocationsArray') or []]
        node_id = int(ident, 16)
        for entry in properties.get('TravelDestinationRecordArray') or []:
            if not isinstance(entry, dict):
                continue
            route = entry.get('TravelDestinationRoute')
            if not route:
                continue
            prices.setdefault(str(route), entry.get('TravelDestinationCost'))
            sold.setdefault(node_id, []).append((route, entry.get('TravelDestinationCost')))
        nodes[str(node_id)] = {
            'id': node_id,
            'home': home,
            'home_name': (destinations.get(str(home)) or {}).get('name', {}),
            'locations': locations,
        }

    routes = {}
    for ident, row in raw['routes'].items():
        properties = row.get('properties') or {}
        destination = properties.get('TravelRoute_Destination')
        if not destination:
            continue
        actions = [int(value) for value in properties.get('TravelRoute_ActionArray') or []]
        mode = TRAVEL_MODES.get(properties.get('TravelRoute_TravelMode'))
        flags = destination_flags.get(str(destination)) or {'swift': False,
                                                              'paper_items': False}
        route = {'id': int(ident, 16),
                 'destination': destination,
                 'name': localised(properties.get('Name')),
                 'mode': mode,
                 'segments': len(actions),
                 'swift': flags['swift'],
                 'paper_items': flags['paper_items']}
        if str(int(ident, 16)) in prices:
            route['cost'] = prices[str(int(ident, 16))]
        level = properties.get('Usage_MinLevel') or properties.get('Usage_Level')
        if level:
            route['min_level'] = level
        quest = properties.get('Usage_QuestRequirements')
        if quest:
            values = quest if isinstance(quest, list) else [quest]
            if values and isinstance(values[0], dict):
                first = next((value for value in values
                              if value.get('Usage_QuestID')), None)
                if first is not None:
                    status = QUEST_STATUS.get(first.get('Usage_QuestStatus'))
                    route['required_quest'] = ('%d;%s' % (first['Usage_QuestID'], status)
                                               if status else str(first['Usage_QuestID']))
        faction = properties.get('Usage_RequiredFaction')
        if isinstance(faction, dict) and faction.get('Usage_RequiredFaction_DataID'):
            data_id = faction['Usage_RequiredFaction_DataID']
            tier = faction.get('Usage_RequiredFaction_Tier')
            route['required_faction'] = '%d;%d' % (data_id, tier) if tier else str(data_id)
            route['required_faction_name'] = factions.get(str(data_id), '')
            route['required_faction_id'] = data_id
            route['required_faction_tier'] = tier
        routes[str(int(ident, 16))] = route

    for node in nodes.values():
        node['routes'] = []
        for route_id, cost in sold.get(node['id'], []):
            route = routes.get(str(route_id))
            if route is None:
                continue
            entry = dict(route)
            entry['cost'] = cost
            node['routes'].append(entry)

    npcs = {}
    for ident, row in raw['npcs'].items():
        properties = row.get('properties') or {}
        web = properties.get('TravelWebWC')
        if not web:
            continue
        npcs[str(int(ident, 16))] = {
            'id': int(ident, 16),
            'node': web,
            'name': localised(properties.get('Name')),
            'sell_factor': properties.get('TravelWebSellMultiplier'),
            'must_be_discovered': bool(properties.get('Travel_Stablemaster_MustBeDiscovered')),
            'pad': properties.get('TravelPad_Location') or None,
        }
    for ident, npc in npcs.items():
        # Companion places a counter at its travel pad's position; only a
        # counter without a pad falls back to the position dump.
        pad = (raw.get('places') or {}).get(npc.get('pad') or '')
        if pad and pad.get('longitude') is not None:
            npc['positions'] = [{'region': pad.get('region'),
                                 'longitude': pad.get('longitude'),
                                 'latitude': pad.get('latitude'),
                                 'layer': 0, 'instance': 0,
                                 'zone': area_of(pad.get('region'), pad.get('block_x'),
                                                 pad.get('block_y'))}]
    for entry in load_positions(positions_path, set(npcs)):
        npc = npcs[entry['npc']]
        if npc.get('positions') or not npc.get('pad'):
            continue
        position = entry['position']
        position['zone'] = area_of(position.get('region'), position.get('block_x'),
                                   position.get('block_y'))
        npc.setdefault('positions', []).append(position)

    # Convenience on each route: which nodes sell it and which travel NPCs
    # stand at those nodes. The full node and NPC records stay the only home
    # for names, costs and positions; the route carries ids only. The copies
    # inside node['routes'] were made above and stay without these back-links.
    sellers = {}
    for node in nodes.values():
        for entry in node.get('routes') or []:
            sellers.setdefault(entry['id'], set()).add(node['id'])
    masters_by_node = {}
    for npc in npcs.values():
        masters_by_node.setdefault(npc.get('node'), []).append(npc['id'])
    for route in routes.values():
        nodes_for_route = sorted(sellers.get(route['id'], set()))
        if nodes_for_route:
            route['sold_by'] = nodes_for_route
        masters = sorted({npc_id for node_id in nodes_for_route
                          for npc_id in masters_by_node.get(node_id, [])})
        if masters:
            route['masters'] = masters

    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'travel',
              'destinations': destinations, 'nodes': nodes, 'routes': routes,
              'npcs': npcs}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(output)
    return result


def load_positions(path, ids):
    """Positions of the travel NPCs, from the client's position dump."""
    if not path or not Path(path).is_file():
        return []
    wanted = {'%08X' % int(ident) for ident in ids}
    result = []
    with Path(path).open(encoding='utf-8') as handle:
        for line in handle:
            row = json.loads(line)
            did = str(row.get('did') or '').upper()
            if did not in wanted:
                continue
            result.append({
                'npc': str(int(did, 16)),
                'position': {'region': row.get('region'),
                             'longitude': row.get('longitude'),
                             'latitude': row.get('latitude'),
                             'layer': row.get('layer'),
                             'instance': row.get('instance'),
                             'block_x': row.get('block_x'),
                             'block_y': row.get('block_y'),
                             'zone': row.get('area')},
            })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--source', type=Path,
                        default=Path.home() / '.cache/llb-travel-raw/travel-raw.json')
    parser.add_argument('--positions', type=Path,
                        default=data / 'did-positions-2026-11-03/positions.jsonl')
    parser.add_argument('--factions', type=Path, default=data / 'factions.json')
    parser.add_argument('--landblocks', type=Path,
                        default=data / 'landblock-areas.json')
    parser.add_argument('--output', type=Path, default=data / 'travel.json')
    args = parser.parse_args()
    result = build(args.source, args.positions, args.factions, args.output,
                   args.landblocks)
    print('travel: %d destinations, %d nodes, %d routes, %d npcs -> %s'
          % (len(result['destinations']), len(result['nodes']),
             len(result['routes']), len(result['npcs']), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
