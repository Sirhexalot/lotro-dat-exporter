"""Stage 2 for vendors: the client's vendors and barterers as neutral entities.

A vendor page needs four things: the localized name, what it sells, the
occupation the client names, and where it stands. This module joins them from

- ``vendor-items.json``: which vendor sells which item (owner: DidVendor export),
- ``positions.jsonl``: every recorded position of an NPC (exporters/export_positions.py),
- ``raw.jsonl`` of the NPC export: the localized occupation title,
- ``barters.xml``: who barters and with which offers (``barter.py``),
- the item catalogue (``items.json``, neutral): which sold or bartered item the
  catalogue names at all,
- ``places.py``: the room or area a position stands in, from the client's
  landblocks, with the chain above it and its interior picture.

Two inputs are map material that is **not** part of the neutral layer yet and
therefore stay documented parameters:

- ``maps``: the catalogue's map list (``daten/karten.json``) with map id, name
  and tier for the place chain, and the tier to drop region overviews.
- ``interiors``: the recorded crop boxes of the exported room pictures
  (``daten/innenkarten.json``), so a pin lands on the cut-out.

The barter offers are built from the client's ``barters.xml`` inside the
package (``barter.py``), not from the website's ``daten/tausch.json``.

Nothing is guessed: a place without a landblock stays without a name, a vendor
in the client's test areas is dropped, and a sold item the item catalogue does
not name is not stored (a barter offer keeps the goods the file states). Which
of the stored items a consumer can show (a page, an icon) is the consumer's
decision.

    python3 -m llb.catalogue.vendors \
        --output ~/.cache/llb-catalogue
"""
from __future__ import annotations

import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

from . import barter as barter_source
from . import places as place_resolution
from .edges import vocabulary
from .game_maps import DEFAULT_LORE, GameMaps
from .names import clean_name
from .places import DEFAULT_LANDBLOCKS_REPO
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
PROJECT = Path.home() / 'Developer' / 'Lotro'
WORLD = PROJECT / 'lotro-data'
WEB_DATA = PROJECT / 'lotro-log-book' / 'daten'
CATALOGUE = Path.home() / '.cache' / 'llb-catalogue'

DEFAULT_VENDOR_ITEMS = WORLD / 'vendor-items-2026-11-08' / 'vendor-items.json'
DEFAULT_POSITIONS = WORLD / 'did-positions-2026-11-03' / 'positions.jsonl'
DEFAULT_NPCS = WORLD / 'npcs-2026-11-03' / 'raw.jsonl'
DEFAULT_BARTERS = barter_source.DEFAULT_SOURCE
# The client barter export (`exporters/export_barter.py`) is the normal source.
# It sits next to vendors.json in the catalogue cache; the XML is the fallback.
DEFAULT_BARTER_EXPORT = CATALOGUE / 'barter-raw.json'
DEFAULT_MAPS = WEB_DATA / 'karten.json'
DEFAULT_INTERIORS = WEB_DATA / 'innenkarten.json'

# QA-NPCs of the Bullroarer client. They are no live content and disappear
# with their only place in the test tavern. Copies of real NPCs stand there
# too; they keep their page and lose only the place (e.g. Relic of Umbar).
TEST_VENDORS = {'7003E002', '7003DFFE'}


def identifier(raw) -> str:
    """A game id as the eight-digit identifier used across the catalogue."""
    try:
        return '%08X' % (int(raw) & 0xffffffff)
    except (TypeError, ValueError):
        return ''


def load_json(path):
    path = Path(path)
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding='utf-8'))


def vendor_stock(vendor_data, catalogue_items: set[str]) -> dict[str, list[str]]:
    """Vendor id -> sorted item ids it sells, as far as the catalogue names them."""
    rows: dict[str, list[str]] = {ident: [] for ident in vendor_data['vendors']}
    for item, vendor_ids in (vendor_data.get('items') or {}).items():
        item = str(item).upper()
        if item not in catalogue_items:
            continue
        for vendor in vendor_ids:
            vendor = str(vendor).upper()
            if vendor in rows:
                rows[vendor].append(item)
    return {ident: sorted(set(items)) for ident, items in rows.items()}


def barter_stock(source, lore: Path, export: Path | None = None,
                 items: Path | None = None):
    """The barter source: who barters, their profiles and the profile offers.

    `barter.build_from_export()` reads the client export when one is given,
    `barter.build()` the client's ``barters.xml`` otherwise. Returns
    ``(vendors, profiles, item_names, source_name)``. ``vendors`` maps a vendor
    id to its profile ids in file order - with a repeated reference when the
    file has one, because that is what the file says. ``profiles`` maps a
    profile id to its localized name and its offers in definition order, with
    the goods exactly as stated (an item the catalogue does not name stays in
    the offer; a consumer drops what it cannot show).
    """
    titles, vendor_texts = {}, {}
    if export is not None and Path(export).is_file():
        data = barter_source.build_from_export(Path(export), items)
        source_name = Path(export).name
        # The client's occupation title ("Classic", "Elf-smith") sits on the
        # barterer record; keep name and title for vendors the NPC export or
        # the label files do not cover.
        titles = {ident: dict(row.get('title') or {})
                  for ident, row in data['vendors'].items()}
        vendor_texts = data.get('vendor_texts') or {}
    elif source is not None and Path(source).is_file():
        data = barter_source.build(Path(source), lore)
        source_name = Path(source).name
    else:
        return {}, {}, {}, None, {}, {}
    vendors = {ident: list(entry.get('profiles') or []) for ident, entry in data['vendors'].items()}
    # `requires` states what the list needs before it opens (faction, tier,
    # minimum level, world event). The XML fallback knows no such fields, so an
    # older source yields an empty object and the consumer shows nothing.
    profiles = {ident: {'name': profile['name'], 'offers': profile['offers'],
                        'requires': profile.get('requires') or {}}
                for ident, profile in data['profiles'].items()}
    return vendors, profiles, data['names'], source_name, titles, vendor_texts


def barterer_names(barterers: set[str], lore: Path) -> dict[str, dict[str, str]]:
    """Localized NPC labels of the barterers, keyed in decimal in the client."""
    names = {language: {} for language in LANGUAGES}
    if not barterers:
        return names
    for language in LANGUAGES:
        path = Path(lore) / 'labels' / language / 'npc.xml'
        if not path.is_file():
            continue
        for _, row in ET.iterparse(path, events=('end',)):
            if row.tag == 'label' and row.get('value'):
                ident = identifier(row.get('key'))
                if ident in barterers:
                    names[language][ident] = row.get('value').strip()
            row.clear()
    return names


def positions_of(ids: set[str], positions_path, maps: GameMaps) -> dict[str, list[dict]]:
    """Every recorded position of an NPC, with its landblock.

    The block (region, block X, block Y) and the cell are what resolve the place
    later: ``places.enrich()`` reads the area and the room from them.
    """
    result: dict[str, set[tuple]] = defaultdict(set)
    if positions_path is not None and Path(positions_path).is_file():
        with Path(positions_path).open(encoding='utf-8') as handle:
            for line in handle:
                row = json.loads(line)
                if row.get('did') in ids and row.get('instance') == 0:
                    if row.get('latitude') is not None and row.get('longitude') is not None:
                        lat, lon = float(row['latitude']), float(row['longitude'])
                        cell = int(str(row.get('cell') or '0'), 16)
                        result[row['did']].add((int(row.get('region') or 0), lat, lon,
                                                int(row.get('block_x') or 0),
                                                int(row.get('block_y') or 0), cell))
    out = {}
    for ident in ids:
        rows = []
        for region, lat, lon, bx, by, cell in sorted(result.get(ident, ())):
            rows.append({'region': region, 'lat': round(lat, 5), 'lon': round(lon, 5),
                         'block': [region, bx, by, cell],
                         'map': maps.attribute(lat, lon, region)})
        out[ident] = rows
    return out


def place_to_catalogue(spot: dict) -> dict:
    """A resolved place in readable field names."""
    out = {}
    if 'region' in spot:
        out['region'] = spot['region']
    out['latitude'] = spot['lat']
    out['longitude'] = spot['lon']
    out['block'] = spot['block']
    out['map_id'] = spot.get('map')
    if 'ort' in spot:
        out['place'] = spot['ort']
    if 'kette' in spot:
        out['chain'] = [{'id': part['id'], 'tier': part['tier'], 'name': part['name'],
                         'map_id': part.get('map'), 'map_tier': part.get('maptier')}
                        for part in spot['kette']]
    if 'bild' in spot:
        out['room_picture'] = spot['bild']
    if 'pin_x' in spot:
        out['pin'] = {'x': spot['pin_x'], 'y': spot['pin_y']}
    return out


def place_to_source(place: dict) -> dict:
    """Reverse for round-trip checks and tools that still read the old shape."""
    out = {}
    if 'region' in place:
        out['region'] = place['region']
    out['lat'] = place['latitude']
    out['lon'] = place['longitude']
    out['block'] = place['block']
    out['map'] = place.get('map_id')
    if 'place' in place:
        out['ort'] = place['place']
    if 'chain' in place:
        out['kette'] = [{'id': part['id'], 'tier': part['tier'], 'name': part['name'],
                         'map': part.get('map_id'), 'maptier': part.get('map_tier')}
                        for part in place['chain']]
    if 'room_picture' in place:
        out['bild'] = place['room_picture']
    if 'pin' in place:
        out['pin_x'] = place['pin']['x']
        out['pin_y'] = place['pin']['y']
    return out


def without_test_places(vendors: dict) -> dict:
    """Leave out places in the client's test areas.

    The Eyes and Guard Tavern (and the two test areas next to it) is shipped in
    every client but only the Bullroarer server opens it. ``places.enrich()``
    marks such places after resolving their landblock. A copy of a real NPC
    stays as a page without a place; only a QA NPC disappears with its tavern
    place.
    """
    result = {}
    for ident, row in vendors.items():
        spots = row.get('places') or []
        clean = [place for place in spots if not place.get('testort')]
        if spots and not clean and ident in TEST_VENDORS:
            continue
        row['places'] = clean
        result[ident] = row
    return result


def build(output, vendor_items=DEFAULT_VENDOR_ITEMS, positions=DEFAULT_POSITIONS,
          npcs=DEFAULT_NPCS, barters=DEFAULT_BARTERS, items=None,
          maps=DEFAULT_MAPS, interiors=DEFAULT_INTERIORS, lore=DEFAULT_LORE,
          landblocks_repo=DEFAULT_LANDBLOCKS_REPO, barter_export=None) -> dict:
    output = Path(output)
    items_path = Path(items) if items is not None else output / 'items.json'
    vendor_data = load_json(vendor_items)
    if vendor_data is None:
        raise FileNotFoundError('vendor export missing: %s' % vendor_items)
    item_data = load_json(items_path)
    if item_data is None:
        raise FileNotFoundError('neutral item catalogue missing: %s' % items_path)
    catalogue_items = set(item_data.get('items') or {})
    vendors = vendor_data['vendors']

    stock = vendor_stock(vendor_data, catalogue_items)
    (barter_vendors, barter_profiles, price_names, source, barter_titles,
     barter_texts) = barter_stock(barters, lore, barter_export, items)
    barterers = set(barter_vendors)
    goods = {ident: {item for profile_id in profile_ids
                     for offer in (barter_profiles.get(profile_id) or {}).get('offers') or []
                     for item, _ in offer.get('receive') or [] if item in catalogue_items}
             for ident, profile_ids in barter_vendors.items()}
    pure = {ident for ident in barterers - set(vendors) if goods.get(ident)}
    names = barterer_names(pure, lore)

    raw = {}
    if npcs is not None and Path(npcs).is_file():
        for line in Path(npcs).read_text(encoding='utf-8').splitlines():
            row = json.loads(line)
            if row.get('id') in vendors:
                raw[row['id']] = row

    game = GameMaps(lore)
    # Pure barterers stand in the position export too.
    spots = positions_of(set(vendors) | pure, positions, game)
    map_list = load_json(maps) or []
    # A region overview (tier 1, e.g. Eriador) is no landscape: the map app does
    # not open it, and its wide frame catches interior coordinates that really
    # belong to a room (Thorin's Hall, unfinished client content). A pin on it
    # would be invented.
    known = {str(row['idx']) for row in map_list if (row.get('tier') or 0) != 1}
    resolved = []

    def place_rows(ident):
        rows = [{**spot, 'map': spot['map'] if spot['map'] is not None
                 and str(spot['map']) in known else None}
                for spot in spots.get(ident, [])]
        # The position export keys its records in decimal; the catalogue uses hex.
        resolved.extend((int(ident, 16), row) for row in rows)
        return rows

    result = {}
    for ident, vendor in vendors.items():
        properties = (raw.get(ident) or {}).get('properties') or {}
        occupation = properties.get('OccupationTitle') or {}
        texts = occupation.get('texts') if isinstance(occupation, dict) else {}
        row = {
            'id': ident,
            'name': vendor.get('n') or {},
            'type': 'both' if ident in barterers else 'vendor',
            'title': {language: clean_name((texts or {}).get(language, ''), language)
                      for language in LANGUAGES},
            'places': place_rows(ident),
            'stock': stock.get(ident) or [],
        }
        if ident in barterers:
            row['barters'] = True
        result[ident] = row
    for ident in sorted(pure):
        localized = {language: names[language].get(ident, '') for language in LANGUAGES}
        if not any(localized.values()):
            continue
        result[ident] = {
            'id': ident,
            'name': localized,
            'type': 'barter',
            # No localized occupation in the client; empty instead of English.
            'title': {language: '' for language in LANGUAGES},
            'places': place_rows(ident),
            'stock': [],
        }

    for ident, title in barter_titles.items():
        row = result.get(ident)
        if row is not None and not any((row.get('title') or {}).values()) \
                and any(title.values()):
            row['title'] = title

    place_resolution.enrich(resolved, lore,
                            maps_path=maps, interiors_path=interiors,
                            landblocks_repo=landblocks_repo)
    del resolved
    result = without_test_places(result)
    for row in result.values():
        row['places'] = [place_to_catalogue(place) for place in row['places']]

    return {
        'schema': SCHEMA,
        'generator_version': __version__,
        'kind': 'vendors',
        'count': len(result),
        # The barter source names the file actually read: the client export when
        # it exists, the XML fallback otherwise.
        'sources': _sources(vendor_items, positions, npcs,
                            barter_export if barter_export is not None
                            and Path(barter_export).is_file() else barters,
                            items_path, maps, interiors),
        'vendors': result,
        # The barter relation is its own entity: vendor -> profiles and the
        # profiles with their localized name and offers in definition order,
        # including a barterer that has no page. A consumer filters the offers
        # to the items it can show and sorts them.
        'barter': {
            'source': source,
            'vendors': dict(barter_vendors),
            'profiles': dict(barter_profiles),
            'names': dict(price_names),
            'vendor_texts': dict(barter_texts),
        },
    }


def write_edges(catalogue: dict, output, items_path=None) -> list:
    """`sold_by` and `bartered_for` edges from the vendor stocks.

    Both point from the item to the vendor: a vendor sells an item, a vendor
    hands an item out for barter. The price is not an edge attribute; it stays
    with the vendor row and in the barter profiles, where one item can have
    several offers. An item the item catalogue does not hold gets no edge: the
    source stays in the profiles, the edge resolves.
    """
    output = Path(output)
    known = None
    if items_path is not None and Path(items_path).is_file():
        known = set(json.loads(Path(items_path).read_text(encoding='utf-8'))
                    .get('items') or {})
    rows = []
    for ident, vendor in sorted(catalogue['vendors'].items()):
        for item in vendor.get('stock') or []:
            rows.append({'from': {'type': 'item', 'id': item},
                         'to': {'type': 'vendor', 'id': ident},
                         'kind': 'sold_by',
                         'attributes': {},
                         'source': 'stock'})
    profiles = (catalogue.get('barter') or {}).get('profiles') or {}
    for ident, profile_ids in sorted(((catalogue.get('barter') or {}).get('vendors') or {}).items()):
        if ident not in catalogue['vendors']:
            continue  # A barterer without a name has no page and no edges.
        for profile_id in profile_ids:
            for offer in (profiles.get(profile_id) or {}).get('offers') or []:
                for item, _ in offer.get('receive') or []:
                    if known is not None and item not in known:
                        continue
                    rows.append({'from': {'type': 'item', 'id': item},
                                 'to': {'type': 'vendor', 'id': ident},
                                 'kind': 'bartered_for',
                                 'attributes': {},
                                 'source': 'barter'})
    seen, unique = set(), []
    for row in rows:
        key = (row['from']['id'], row['to']['id'], row['kind'])
        if key not in seen:
            seen.add(key)
            unique.append(row)
    target = output / 'vendor-edges.json'
    temp = target.with_name(target.name + '.new')
    with temp.open('w', encoding='utf-8') as handle:
        json.dump({'schema': SCHEMA, 'generator_version': __version__, 'kind': 'vendor-edges', 'count': len(unique),
                   'vocabulary': vocabulary(), 'edges': unique},
                  handle, ensure_ascii=False, separators=(',', ':'))
        handle.write('\n')
    temp.replace(target)
    return unique


def _sources(*paths) -> dict:
    """sha256 per input file, so a catalogue names the state it was built from."""
    out = {}
    for path in paths:
        if path is None:
            continue
        path = Path(path)
        if path.is_file():
            out[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def write(catalogue: dict, output) -> Path:
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    target = output / 'vendors.json'
    temp = target.with_name(target.name + '.new')
    with temp.open('w', encoding='utf-8') as handle:
        json.dump(catalogue, handle, ensure_ascii=False, separators=(',', ':'))
        handle.write('\n')
    temp.replace(target)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output', type=Path, default=CATALOGUE,
                        help='catalogue directory (vendors.json is written here)')
    parser.add_argument('--vendor-items', type=Path, default=DEFAULT_VENDOR_ITEMS)
    parser.add_argument('--positions', type=Path, default=DEFAULT_POSITIONS)
    parser.add_argument('--npcs', type=Path, default=DEFAULT_NPCS,
                        help='raw.jsonl of the NPC export (occupation titles)')
    parser.add_argument('--barters', type=Path, default=DEFAULT_BARTERS,
                        help="Companion's barters.xml (fallback)")
    parser.add_argument('--barter-export', type=Path, default=DEFAULT_BARTER_EXPORT,
                        help='barter-raw.json from exporters/export_barter.py; '
                             'wins over --barters (default: ~/.cache/llb-catalogue/'
                             'barter-raw.json)')
    parser.add_argument('--items', type=Path, default=None,
                        help='neutral item catalogue (default: <output>/items.json)')
    parser.add_argument('--maps', type=Path, default=DEFAULT_MAPS,
                        help='map list for place chains (daten/karten.json)')
    parser.add_argument('--interiors', type=Path, default=DEFAULT_INTERIORS,
                        help='crop boxes of room pictures (daten/innenkarten.json)')
    parser.add_argument('--lore', type=Path, default=DEFAULT_LORE)
    parser.add_argument('--landblocks', type=Path, default=DEFAULT_LANDBLOCKS_REPO,
                        help='landblocks.xml of the Companion checkout '
                             '(default: the newest of checkout and lore folder)')
    parser.add_argument('--still', action='store_true')
    args = parser.parse_args()
    catalogue = build(args.output, args.vendor_items, args.positions, args.npcs, args.barters,
                      args.items, args.maps, args.interiors, args.lore, args.landblocks,
                      args.barter_export)
    target = write(catalogue, args.output)
    items_path = Path(args.items) if args.items is not None else args.output / 'items.json'
    edges = write_edges(catalogue, args.output, items_path)
    if not args.still:
        vendors = catalogue['vendors']
        print('vendors: %d -> %s' % (catalogue['count'], target))
        print('  edges:', len(edges), '->', args.output / 'vendor-edges.json')
        print('  with a place:', sum(bool(row['places']) for row in vendors.values()),
              ' with a map:', sum(any(place['map_id'] is not None for place in row['places'])
                                  for row in vendors.values()),
              ' with a room:', sum(any(place.get('place') for place in row['places'])
                                   for row in vendors.values()),
              ' with a chain:', sum(any(place.get('chain') for place in row['places'])
                                    for row in vendors.values()))
        barter = catalogue['barter']
        print('  with stock:', sum(bool(row['stock']) for row in vendors.values()),
              ' barter vendors:', len(barter['vendors']),
              ' profiles:', len(barter['profiles']),
              ' offers:', sum(len(profile['offers']) for profile in barter['profiles'].values()))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
