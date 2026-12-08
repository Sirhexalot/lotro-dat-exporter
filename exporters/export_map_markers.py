"""Every map marker the client knows, for the map layers and their sources.

Companion builds its marker table from four position sources and classifies
each object by its record's class index:

- landblock generators (`GeneratorPoint` -> position set -> weenie -> profile),
- quest target positions (the client geo record: world and content layers plus
  achievable entries),
- map notes (`0x0E000006`, with their type bit set giving the category), and
- quest map notes (`0x0E400000`).

A marker is kept only when `MarkerUtils.accept` would keep it: known class
index, not one of the engineering objects, and no placeholder name. The
category is the class index mapping (70 NPC, 71 monster, 72 container, 73 item,
74 landmark, 75 hotspot, 76 door, 78 critter) unless the object is a resource
node (50) or a crop (77), which the classifier overrides.

    python3 exporters/export_map_markers.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --areas ../lotro-data/landblock-areas.json \
        --output ../lotro-data/map-markers.json
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
import sys
from pathlib import Path

from llb.dat.archive import DatArchive
from llb.dat.backend import source_for
from llb.dat.geo import GEO_ATTRIBUTE
from llb.dat.properties import Reader, read_position, read_string_info
from llb.dat.wstate import CLASS_LIBRARY_ID, decode_wstate, load_classes_registry

from export_resource_markers import (Blocks, Records, REGIONS, classify,
                                     map_coordinates, names_of, prop_int,
                                     resolve_profile)

QUEST_MAP_NOTES_DID = 0x0E400000

# Class index -> marker category (Companion's CategoriesConstants).
CLASS_CATEGORIES = {
    1723: 71,    # MonsterTemplate
    1724: 70,    # NPC
    815: 48,     # Waypoint
    794: 72,     # GameplayContainer
    804: 55,     # Milestone
    793: 76,     # Door
    796: 73,     # IItem
    1210: 74,    # Landmark
    1170: 75,    # Hotspot
}
REJECTED_CLASSES = {0, 663, 1113, 1445, 1843, 1892, 2516, 1725, 1510, 1170}
REJECTED_DIDS = {
    1879131572, 1879077024, 1879152898, 1879343958, 1879231787, 1879182362,
    1879095684, 1879153040, 1879199964, 1879181880, 1879157753, 1879078044,
    1879095474, 1879334488, 1879288379, 1879086367, 1879248354, 1879277552,
    1879200630,
}
REJECTED_NAMES = ('DNT', 'TBD', 'GNDN', 'Random Box',
                  'Invisible Collision Waypoint', 'Hotspot Quest Detector',
                  'PatrolBox')
OTHER_CATEGORY = 100
MONSTER_WEENIE = 65615
CRITTER_SPECIES = 27
# NPC records the client files as animals (Companion's CRITTER_NPC).
CRITTER_NPC = {
    1879363746, 1879080635, 1879061185, 1879077970, 1879078196, 1879358942,
    1879255968, 1879339414, 1879079062, 1879077352, 1879078796, 1879076795,
    1879204319, 1879078100, 1879363747,
}

# Companion resolves the category of duplicate markers (same DID and position)
# in favour of the more specific one (MarkerDuplicatesRemover).
MERGE = {
    70: {22, 23, 24, 27, 29, 31, 33, 38, 40, 42, 51, 52, 53, 54, 58, 60, 61, 63},
    75: {45},
    73: {34, 45},
    74: {2, 21, 30, 31, 39, 41, 43, 51, 56, 57, 58},
    43: {39},
    55: {57},
    27: {73},
}


def merged_category(current: int, other: int) -> int:
    """The category two markers for one spot share, or `current` if unclear."""
    if other in MERGE.get(current, ()):
        return other
    if current in MERGE.get(other, ()):
        return current
    return current


class Identifications:
    """DID -> class index and localized name, cached."""

    def __init__(self, source, records: Records):
        self.archive = source.archive
        self.records = records
        self._classes: dict[int, int] = {}

    def class_index(self, ident: int) -> int:
        if ident not in self._classes:
            data = self.archive.read(ident)
            if data:
                reader = Reader(data)
                reader.u32()                   # record id
                self._classes[ident] = reader.u32()
            else:
                self._classes[ident] = 0
        return self._classes[ident]


def low_bit_category(type_flags: int) -> int | None:
    """The category a map note's type bit set names (lowest bit + 1)."""
    if not type_flags:
        return None
    return (type_flags & -type_flags).bit_length()


def accept(ident: int, class_index: int, names: dict[str, str]) -> bool:
    if class_index in REJECTED_CLASSES:
        return False
    if ident in REJECTED_DIDS:
        return False
    for text in names.values():
        if any(marker in text for marker in REJECTED_NAMES):
            return False
    return True


def add_marker(rows: dict, ids: dict, source, identifications: Identifications,
               records: Records, ident: int, position, zone: int,
               category_override=None):
    class_index = identifications.class_index(ident)
    properties = records.get(ident)
    names = names_of(properties, source.context) if properties else {}
    if not accept(ident, class_index, names):
        return
    category = category_override or CLASS_CATEGORIES.get(class_index, OTHER_CATEGORY)
    if ((prop_int(properties, 'WeenieType') == MONSTER_WEENIE
         and prop_int(properties, 'Agent_Species') == CRITTER_SPECIES)
            or ident in CRITTER_NPC):
        category = 78                          # critter
    result = classify(properties, ident) if properties else None
    if result is not None:
        category = result[0]                   # resource node 50 or crop 77
    longitude, latitude = map_coordinates(position)
    key = (position.region, ident, round(longitude, 6), round(latitude, 6))
    old = rows.get(key)
    if old is None:
        rows[key] = (position.region, position.block_x, position.block_y,
                     longitude, latitude, ident, category, zone)
    elif old[6] != category:
        rows[key] = old[:6] + (merged_category(old[6], category),) + old[7:]
    if ident not in ids:
        ids[ident] = {'category': category, 'name': names}


def generator_rows(client: Path, source, records: Records, blocks: Blocks,
                   ids: dict, rows: dict, identifications: Identifications):
    """Resource nodes and everything else a landblock generator spawns."""
    profiles: dict[tuple, set[int]] = {}
    position_sets: dict[int, frozenset | None] = {}
    for region in REGIONS:
        path = client / ('client_cell_%d.dat' % region)
        if not path.is_file():
            continue
        archive = DatArchive(path).open()
        base = 0x80200000 + region * 0x10000
        for ident in sorted(entry for entry in archive.index()
                            if base <= entry < base + 0x10000):
            data = archive.read(ident)
            if data is None:
                continue
            try:
                block = read_block(data, source.decoder)
            except Exception:
                continue
            points = {entity.iid: entity for entity in block.entities
                      if entity.type == 3 and entity.position}
            if not points:
                continue
            links: dict[int, list] = {}
            for link in block.links:
                if link.type == 7 and link.to_iid in points:
                    links.setdefault(link.to_iid, []).append(link)
            if not links:
                continue
            block_x = (ident - base) // 0x100
            block_y = (ident - base) % 0x100
            blocks.remember(region, block_x, block_y, block)
            for point_iid, entity in points.items():
                for link in links.get(point_iid) or []:
                    weenie = block.weenies.get(link.from_iid)
                    if weenie is None:
                        continue
                    profile = weenie.properties.get('Generator_ProfileDID')
                    if profile is None or not profile.value:
                        continue
                    if weenie.iid not in position_sets:
                        limit = weenie.properties.get('Generator_PositionSetLimitArray')
                        values = set()
                        if limit is not None:
                            for entry in limit.value:
                                value = (entry.get('Generator_PositionSetID')
                                         if entry else None)
                                if value is not None:
                                    values.add(value.value)
                        position_sets[weenie.iid] = frozenset(values) if values else None
                    for did in resolve_profile(records, int(profile.value), profiles,
                                               position_sets[weenie.iid]):
                        position = generator_position(region, block_x, block_y, entity)
                        add_marker(rows, ids, source, identifications, records,
                                   did, position, blocks.zone(position))
        archive.close()
        print('region %d: %d markers' % (region, len(rows)), file=sys.stderr)


def generator_position(region: int, block_x: int, block_y: int, entity):
    from llb.dat.properties import Position
    x, y, z = entity.position
    return Position(region=region, block_x=block_x, block_y=block_y, x=x, y=y, z=z)


def read_block(data, decoder):
    from llb.dat.landblock import read_landblock
    return read_landblock(data, decoder)


def geo_rows(client: Path, source, records: Records, blocks: Blocks,
             ids: dict, rows: dict, identifications: Identifications):
    archive = DatArchive(client / 'client_gamelogic.dat').open()
    registry = load_classes_registry(archive.read(CLASS_LIBRARY_ID))
    data_set = decode_wstate(archive.read(0x70019558), registry)
    archive.close()
    instance = data_set.value_for_orphan()
    if instance is None:
        return
    geo = instance.get(GEO_ATTRIBUTE)
    if geo is None:
        return

    def add(did, position):
        add_marker(rows, ids, source, identifications, records, did, position,
                   blocks.zone(position))

    for did, positions in geo.world.items():
        for position in positions:
            add(did, position)
    for layer in geo.layers.values():
        for did, positions in layer.items():
            for position in positions:
                add(did, position)
    for achievable in geo.achievements:
        for objective in achievable.objectives:
            for condition in achievable.conditions(objective):
                for item in achievable.items(objective, condition):
                    add(item.did, item.position)
    print('geo: %d markers' % len(rows), file=sys.stderr)


def map_note_rows(client: Path, source, records: Records, ids: dict, rows: dict,
                  identifications: Identifications):
    archive = DatArchive(client / 'client_general.dat').open()
    data = archive.read(0x0E000006)
    archive.close()
    if data is None:
        return
    reader = Reader(data)
    reader.u32()
    count = reader.u32()
    loaded = 0
    while loaded < count and reader.remaining > 4:
        position = read_position(reader)
        area = reader.u32()
        dungeon = reader.u32()
        note = reader.u32()
        if position is None:
            reader.u8()
            continue
        source.decoder._read_property(reader, False)   # content layers
        read_string_info(reader)                       # display text
        reader.u32()                                   # icon
        reader.u32()                                   # level code
        note_type = reader.u64()
        reader.u8()                                    # padding
        if note_type == 1:
            read_position(reader)                      # link destination
            reader.u32()                               # destination zone
        reader.f32()
        reader.f32()
        reader.u32()
        source.decoder._read_set(reader)
        loaded += 1
        add_marker(rows, ids, source, identifications, records, note, position,
                   dungeon or area, low_bit_category(note_type))
    print('map notes: %d markers' % len(rows), file=sys.stderr)


def quest_map_note_rows(client: Path, source, records: Records, ids: dict,
                        rows: dict, identifications: Identifications):
    archive = DatArchive(client / 'client_general.dat').open()
    data = archive.read(QUEST_MAP_NOTES_DID)
    archive.close()
    if data is None:
        return
    reader = Reader(data)
    reader.u32()
    count = reader.u32()
    for _ in range(count):
        position = read_position(reader)
        area = reader.u32()
        dungeon = reader.u32()
        note = reader.u32()
        source.decoder._read_property(reader, False)   # content layers
        source.decoder._read_set(reader)               # quest dispenser info
        if position is not None:
            add_marker(rows, ids, source, identifications, records, note, position,
                       dungeon or area)
    print('quest map notes: %d markers' % len(rows), file=sys.stderr)


def build(client: Path, areas_path: Path) -> dict:
    areas = json.loads(areas_path.read_text(encoding='utf-8'))['regions']
    source = source_for(client, ['de', 'en', 'fr'])
    records = Records(source)
    idents = Identifications(source, records)
    blocks = Blocks(client, source, areas)
    ids: dict[int, dict] = {}
    rows: dict[tuple, tuple] = {}

    # Companion's order: map notes, quest map notes, quest targets, landblocks.
    # The first marker for a spot wins when categories do not resolve.
    map_note_rows(client, source, records, ids, rows, idents)
    quest_map_note_rows(client, source, records, ids, rows, idents)
    geo_rows(client, source, records, blocks, ids, rows, idents)
    generator_rows(client, source, records, blocks, ids, rows, idents)

    ordered = sorted(rows.values(), key=lambda row: (row[0], row[1], row[2],
                                                     row[5], row[3], row[4]))
    return {
        'schema': 1,
        'kind': 'map-markers',
        'count': len(ordered),
        'markers': [list(row) for row in ordered],
        'kinds': {('%08X' % ident): entry for ident, entry in sorted(ids.items())},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    root = Path.home() / 'Developer' / 'Lotro' / 'lotro-data'
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--areas', type=Path,
                        default=root / 'landblock-areas.json')
    parser.add_argument('--output', type=Path, default=root / 'map-markers.json')
    args = parser.parse_args()
    result = build(args.client, args.areas)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('map markers: %d rows, %d kinds -> %s'
          % (result['count'], len(result['kinds']), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
