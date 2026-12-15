"""Stage 2 for landmarks: name, the entries that lead there and the map pin.

Inputs are the client's landmark records and location targets in the DAT export
and the position export; the map table is the catalogue's own. Ported from the
website's `tools/build_landmarken.py`: the most detailed map of the landmark's
game region that holds the point wins, and a point set that no single map holds
keeps its coordinates but gets no pin.

    python3 -m llb.catalogue.landmarks \
        --export ../lotro-data/full-dat-en-de-fr-2026-11-03 \
        --positions ../lotro-data/did-positions-2026-11-03/positions.jsonl \
        --maps ../lotro-data/map-definitions.json \
        --output ~/.cache/llb-catalogue
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from .game_maps import GameMaps
from . import places as place_resolution
from .. import __version__

DATA = Path.home() / 'Developer/Lotro/lotro-data'
EXPORT = DATA / 'full-dat-en-de-fr-2026-11-03'
POSITIONS = DATA / 'did-positions-2026-11-03' / 'positions.jsonl'
MAPS = DATA / 'map-definitions.json'
ENUMS = DATA / 'enums/enum-names.json'
LANGUAGES = ('de', 'en', 'fr')
SCHEMA = 1


def texts(value):
    """A client text field as {de, en, fr}; markup stays for the consumer."""
    if not isinstance(value, dict):
        return {language: '' for language in LANGUAGES}
    values = value.get('texts') or {}
    return {language: str(values.get(language) or '') for language in LANGUAGES}


def enum_keys(path, table):
    """One client enum table as code -> literal key (the first language)."""
    if not path or not Path(path).is_file():
        return {}
    payload = json.loads(Path(path).read_text(encoding='utf-8'))
    rows = payload.get(table) or {}
    result = {}
    for code, labels in rows.items():
        try:
            number = int(code)
        except (TypeError, ValueError):
            continue
        if isinstance(labels, dict):
            for language in ('en', 'de', 'fr'):
                value = labels.get(language)
                if isinstance(value, str) and value.strip():
                    result[number] = value.strip()
                    break
    return result


def load_positions(path):
    """World position first, then every non-instance placement of the landmark."""
    world, every = {}, defaultdict(list)
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        if entry.get('instance') not in (0, None):
            continue
        every[entry['did']].append(entry)
        if entry.get('layer') in (0, None):
            world.setdefault(entry['did'], entry)
    return world, every


def map_tiers(maps):
    """The depth of a map in its parent chain: 1 is a region overview."""
    tiers = {}

    def depth(ident, seen=()):
        if ident in tiers:
            return tiers[ident]
        entry = maps.get(ident)
        if entry is None or entry.get('parent') in seen:
            tiers[ident] = 1
        elif not entry.get('parent'):
            tiers[ident] = 1
        else:
            tiers[ident] = depth(entry['parent'], seen + (ident,)) + 1
        return tiers[ident]

    for ident in maps:
        depth(ident)
    return tiers


def maps_by_region(game, tiers):
    groups = defaultdict(list)
    for ident, entry in game.maps.items():
        if not entry.get('bounds'):
            continue
        groups[entry.get('region')].append({**entry, 'idx': ident,
                                            'tier': tiers.get(ident, 1)})
    return groups


def fitting_map(groups, region, lat, lon):
    """The most detailed map of this game region that holds the point."""
    candidates = groups.get(region) or [karte for rows in groups.values() for karte in rows]
    hits = [karte for karte in candidates
            if karte['south'] <= lat <= karte['north']
            and karte['west'] <= lon <= karte['east']]
    if not hits:
        return None
    return max(hits, key=lambda karte: (karte['tier'], karte['north'] - karte['south']))


def maps_at(groups, point):
    return {karte['idx']: karte for karte in groups.get(point.get('region')) or []
            if karte['south'] <= float(point['latitude']) <= karte['north']
            and karte['west'] <= float(point['longitude']) <= karte['east']}


def deepest(maps):
    if not maps:
        return {}
    level = max(karte['tier'] for karte in maps.values())
    return {ident: karte for ident, karte in maps.items() if karte['tier'] == level}


def common_map(groups, points):
    """One map for a landmark whose world layer has no single position.

    A map is only taken when it holds every recorded point: either it is the
    single common map, or every point's most detailed map is the same one. A
    continent overview alone is no answer.
    """
    shared, deepest_sets = None, None
    for point in points:
        own = maps_at(groups, point)
        if not own:
            return None
        shared = own if shared is None else {
            ident: karte for ident, karte in own.items() if ident in shared}
        own_deep = deepest(own)
        deepest_sets = own_deep if deepest_sets is None else {
            ident: karte for ident, karte in own_deep.items() if ident in deepest_sets}
        if not shared or not deepest_sets:
            return None
    if len(shared) == 1:
        karte = next(iter(shared.values()))
        return karte if karte['tier'] > 1 else None
    if len(deepest_sets) == 1:
        return next(iter(deepest_sets.values()))
    return None


def build(export, positions_path, maps_path, output, enums_path=None):
    export = Path(export)
    landmarks = json.loads((export / 'landmarks.json').read_text(encoding='utf-8'))
    locations = json.loads((export / 'locations.json').read_text(encoding='utf-8'))
    discoverable_keys = enum_keys(enums_path or ENUMS, 'MapNoteDiscoverable')
    game = GameMaps(map_file=maps_path)
    tiers = map_tiers(game.maps)
    groups = maps_by_region(game, tiers)

    targets = defaultdict(list)
    for entry in locations:
        target = entry.get('target_id')
        if target:
            targets[target].append(entry['id'])

    world, every = load_positions(positions_path)
    pages = {}
    without_place = 0
    for entry in landmarks:
        ident = entry['id']
        name = texts(entry.get('title'))
        if not name['de'] and not name['en']:
            continue
        page = {'name': name, 'targets': sorted(set(targets.get(ident, [])))}
        code = (entry.get('properties') or {}).get('MapNote_Discoverable')
        if isinstance(code, int) and code > 0:
            # The client's enum 587202671 names the discoverable map note; it
            # is an identity code, not a boolean flag. 0 (Invalid) and an
            # absent property stay out.
            page['map_note_discoverable'] = code
            key = discoverable_keys.get(code)
            if key:
                page['map_note_discoverable_key'] = key
        placed = []
        for point in every.get(ident, []):
            row = {key: point.get(key) for key in
                   ('layer', 'region', 'instance', 'cell', 'block_x', 'block_y',
                    'longitude', 'latitude') if point.get(key) is not None}
            if row:
                placed.append(row)
        if placed:
            page['placements'] = placed
        spot = world.get(ident)
        karte = None
        if spot:
            lat, lon = float(spot['latitude']), float(spot['longitude'])
            karte = fitting_map(groups, spot.get('region'), lat, lon)
        elif every.get(ident):
            spot = every[ident][0]
            lat, lon = float(spot['latitude']), float(spot['longitude'])
            karte = common_map(groups, every[ident])
        if spot:
            page['lat'] = lat
            page['lon'] = lon
            page['game_region'] = spot.get('region')
            page['block'] = [
                int(spot.get('region') or 0),
                int(spot.get('block_x') or 0),
                int(spot.get('block_y') or 0),
                int(str(spot.get('cell') or '0'), 16),
            ]
            if karte:
                width = karte['east'] - karte['west']
                height = karte['north'] - karte['south']
                page['map'] = karte['idx']
                page['x'] = round((lon - karte['west']) / width * 100, 2)
                page['y'] = round((karte['north'] - lat) / height * 100, 2)
                page['area'] = karte['idx']
        else:
            without_place += 1
        pages[ident] = page

    # The same landblock resolver as vendors and quest givers: a room is not on
    # a world map, whatever frame its coordinates fall into. Test places are
    # dropped instead of being published without a name.
    resolved = [(int(ident, 16), page) for ident, page in pages.items() if page.get('block')]
    place_resolution.enrich(resolved)
    for ident in [key for key, page in pages.items() if page.get('testort')]:
        pages.pop(ident)

    payload = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'landmarks', 'count': len(pages),
               'landmarks': pages,
               'counts': {'without_place': without_place,
                          'with_target': sum(1 for page in pages.values() if page['targets']),
                          'with_map': sum(1 for page in pages.values() if page.get('map')),
                          'with_placements': sum(1 for page in pages.values()
                                                 if page.get('placements')),
                          'placements': sum(len(page.get('placements') or [])
                                            for page in pages.values()),
                          'with_map_note_discoverable': sum(
                              1 for page in pages.values()
                              if 'map_note_discoverable' in page)}}
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    path = output / 'landmarks.json'
    temp = path.with_name(path.name + '.new')
    temp.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(path)
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--export', type=Path, default=EXPORT)
    parser.add_argument('--positions', type=Path, default=POSITIONS)
    parser.add_argument('--maps', type=Path, default=MAPS)
    parser.add_argument('--enums', type=Path, default=ENUMS,
                        help='enum-names.json, for the MapNoteDiscoverable keys')
    parser.add_argument('--output', type=Path, default=Path.home() / '.cache/llb-catalogue')
    args = parser.parse_args()
    payload = build(args.export, args.positions, args.maps, args.output, args.enums)
    counts = payload['counts']
    print('landmarks: %d, with a map %d, with a target %d, without a place %d'
          % (payload['count'], counts['with_map'], counts['with_target'],
             counts['without_place']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
