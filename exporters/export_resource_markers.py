"""Where the client places resource nodes and crop fields.

Resource nodes are not map notes: a landblock generator spawns them. A
`GeneratorPoint` entity is linked to a weenie (`Generator_PositionSet`) whose
properties name a generator profile; the profile resolves (recursively, through
entry and one-of lists with weights) to the DIDs that can stand there. A DID is
a resource node when its record is a gameplay container (`WeenieType` 259) with
`Craft_Resource_Type` other than 0/1/4, and a crop field when it is an item
(`WeenieType` 129) with crop/used-in-crafting flags. Companion marks the first
category 50 and the second 77.

Every marker is one possible place, never a live object. The label is the DID's
own name; the profession is the record's crafting profession (the site maps it
by its English name).

    python3 exporters/export_resource_markers.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --areas ../lotro-data/landblock-areas.json \
        --output ../lotro-data/resource-markers.json
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
import sys
from pathlib import Path

from llb.catalogue.names import clean_name
from llb.dat.archive import DatArchive
from llb.dat.backend import source_for
from llb.dat.jsonout import lon_lat
from llb.dat.landblock import read_landblock
from llb.dat.properties import (DBPROPERTIES_OFFSET, PropertiesSet, Position,
                                Reader, read_position, read_string_info)
from llb.dat.strings import TextContext

BLOCK_INFO_BASE = 0x80200000
MAP_NOTES_DID = 0x0E000006
REGIONS = (1, 2, 3, 4, 5, 6, 14)
LANGUAGES = ('de', 'en', 'fr')
GENERATOR_POINT = 3
GENERATOR_POSITION_SET = 7
NODE_CATEGORY = 50
CROP_CATEGORY = 77
NODE_WEENIE = 259
CROP_WEENIE = 129
# Companion falls back to these ids when a crop record does not name them.
CROP_FALLBACK = {
    1879054949: (1879054946, 1), 1879066722: (1879054946, 1),
    1879070248: (1879054946, 1),
    1879061257: (1879061252, 2), 1879061342: (1879061252, 2),
    1879061395: (1879061252, 2), 1879061345: (1879061252, 2),
    1879061259: (1879061252, 3),
    1879061415: (1879061252, 4), 1879061417: (1879061252, 4),
    1879061399: (1879061252, 5), 1879061414: (1879061252, 5),
    1879061416: (1879061252, 5), 1879061418: (1879061252, 5),
}


def prop_int(props: PropertiesSet, name: str):
    value = props.get(name)
    if value is None or not isinstance(value.value, int):
        return None
    return int(value.value)


class Records:
    """DID -> decoded properties, loaded once."""

    def __init__(self, source):
        self.source = source
        self.decoder = source.decoder
        self._cache: dict[int, PropertiesSet | None] = {}

    def get(self, ident: int) -> PropertiesSet | None:
        if ident not in self._cache:
            data = self.source.archive.read(ident + DBPROPERTIES_OFFSET)
            self._cache[ident] = self.decoder.decode(data) if data else None
        return self._cache[ident]


def resolve_profile(records: Records, profile_did: int,
                    cache: dict[tuple, set[int]], position_sets: frozenset | None = None,
                    depth: int = 0) -> set[int]:
    """The DIDs a generator profile can spawn (weight and position-set rules)."""
    key = (profile_did, position_sets)
    if key in cache:
        return cache[key]
    cache[key] = set()
    if depth > 24:
        return cache[key]
    properties = records.get(profile_did)
    found: set[int] = set()
    if properties is not None:
        def walk(entry):
            if isinstance(entry, (list, tuple)):
                for child in entry:
                    walk(child)
                return
            if not isinstance(entry, PropertiesSet):
                return
            weight = entry.get('GeneratorProfile_Weight')
            if weight is None:
                weight = entry.get('GeneratorProfile_Probability')
            if weight is not None and (weight.value or 0) <= 0:
                return
            position_set = entry.get('GeneratorProfile_PositionSetID')
            if position_sets is not None and position_set is not None \
                    and position_set.value not in position_sets:
                return
            nested = entry.get('GeneratorProfile_Entry')
            if isinstance(nested, PropertiesSet):
                target = nested.get('GeneratorProfile_ProfileDefinition')
                if target is not None and target.value:
                    found.update(resolve_profile(records, target.value, cache,
                                                 position_sets, depth + 1))
            definition = entry.get('GeneratorProfile_ProfileDefinition')
            if definition is not None and definition.value:
                found.update(resolve_profile(records, definition.value, cache,
                                             position_sets, depth + 1))
            one_of = entry.get('GeneratorProfile_OneOf')
            if one_of is not None:
                for child in one_of.value:
                    walk(child)
            entity = entry.get('GeneratorProfile_WSLEntity')
            if entity is not None and entity.value:
                found.add(entity.value)

        array = properties.get('GeneratorProfile_Profile')
        if array is not None:
            for item in array.value:
                walk(item)
    cache[key] = found
    return found


def classify(properties: PropertiesSet, did: int):
    """(category, profession id, tier) of a generator DID, or None."""
    kind = prop_int(properties, 'Craft_Resource_Type')
    weenie = prop_int(properties, 'WeenieType')
    if kind is not None and kind not in (0, 1, 4) and weenie == NODE_WEENIE:
        profession = prop_int(properties, 'Usage_RequiredCraftProfession')
        tier = prop_int(properties, 'Usage_RequiredCraftTier')
        if tier is None:
            tier = (prop_int(properties, 'Usage_RequiredCraftProficiency') or 0) + 1
        return NODE_CATEGORY, profession, tier
    used = prop_int(properties, 'Craft_UsedInCrafting')
    if (kind == 4 or used == 1) and weenie == CROP_WEENIE:
        profession = prop_int(properties, 'CraftTrinket_Profession')
        tier = prop_int(properties, 'CraftTrinket_Tier')
        fallback_profession, fallback_tier = CROP_FALLBACK.get(did, (None, None))
        return (CROP_CATEGORY, profession or fallback_profession,
                tier if tier is not None else fallback_tier)
    return None


def names_of(properties: PropertiesSet, context: TextContext) -> dict[str, str]:
    value = properties.get('Name')
    info = value.complement if value is not None else None
    if info is None:
        return {}
    names = {}
    for language in LANGUAGES:
        text = context.text_for(info, language)
        if text:
            names[language] = clean_name(text, language)
    return names


def profession_names(records: Records, ids: set[int], context) -> dict:
    names = {}
    for ident in sorted(ids):
        properties = records.get(ident)
        value = properties.get('CraftProfession_Name') if properties else None
        info = value.complement if value is not None else None
        row = {}
        if info is not None:
            for language in LANGUAGES:
                text = context.text_for(info, language)
                if text:
                    row[language] = clean_name(text, language)
        if row:
            names['%08X' % ident] = row
    return names


def map_note_rows(client: Path, records: Records) -> list[tuple]:
    """Resource markers that are map notes rather than generator spawns.

    A map note names an object (its DID) at a hand-placed position; the client
    keeps them in `client_general.dat`. Only resource/crop DIDs become markers;
    every entry is read in order (a position-less entry skips one byte, as
    Companion's loader does).
    """
    archive = DatArchive(client / 'client_general.dat').open()
    data = archive.read(MAP_NOTES_DID)
    archive.close()
    if data is None:
        return []
    reader = Reader(data)
    reader.u32()                          # record id
    count = reader.u32()
    rows = []
    loaded = 0
    while loaded < count and reader.remaining > 4:
        position = read_position(reader)
        area = reader.u32()
        dungeon = reader.u32()
        note = reader.u32()
        if position is None:
            reader.u8()
            continue
        decoder = records.decoder
        decoder._read_property(reader, False)      # content layers
        read_string_info(reader)                   # display text
        reader.u32()                               # icon
        reader.u32()                               # level code
        note_type = reader.u64()
        reader.u8()                                # padding
        if note_type == 1:
            read_position(reader)                  # link destination
            reader.u32()                           # destination zone
        reader.f32()                               # minimum range
        reader.f32()                               # maximum range
        reader.u32()                               # discoverable index
        decoder._read_set(reader)                  # game specific properties
        loaded += 1
        if note_type == 1:
            continue
        properties = records.get(note)
        result = classify(properties, note) if properties else None
        if result is None:
            continue
        category, profession, tier = result
        zone = dungeon or area
        longitude, latitude = lon_lat(position)
        rows.append((position.region, position.block_x, position.block_y,
                     longitude, latitude, note, category, zone, profession))
    return rows


def build(client: Path, areas_path: Path) -> dict:
    areas = json.loads(areas_path.read_text(encoding='utf-8'))['regions']
    markers = {}
    kinds = {}
    professions = set()
    source = source_for(client, list(LANGUAGES))
    context = source.context
    records = Records(source)
    profiles: dict[tuple, set[int]] = {}
    classifications: dict[int, tuple | None] = {}
    position_sets: dict[int, frozenset | None] = {}
    for region in REGIONS:
        archive_path = client / ('client_cell_%d.dat' % region)
        if not archive_path.is_file():
            continue
        archive = DatArchive(archive_path).open()
        base = BLOCK_INFO_BASE + region * 0x10000
        ids = sorted(ident for ident in archive.index()
                     if base <= ident < base + 0x10000)
        region_areas = areas.get(str(region)) or {}
        for ident in ids:
            data = archive.read(ident)
            if data is None:
                continue
            try:
                block = read_landblock(data, source.decoder)
            except Exception:
                continue
            points = {entity.iid: entity for entity in block.entities
                      if entity.type == GENERATOR_POINT and entity.position}
            if not points:
                continue
            links: dict[int, list] = {}
            for link in block.links:
                if link.type == GENERATOR_POSITION_SET and link.to_iid in points:
                    links.setdefault(link.to_iid, []).append(link)
            if not links:
                continue
            block_x = (ident - base) // 0x100
            block_y = (ident - base) % 0x100
            zone = region_areas.get('%d,%d' % (block_x, block_y)) or 0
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
                            for limit_entry in limit.value:
                                value = (limit_entry.get('Generator_PositionSetID')
                                         if limit_entry else None)
                                if value is not None:
                                    values.add(value.value)
                        position_sets[weenie.iid] = frozenset(values) if values else None
                    for did in resolve_profile(records, int(profile.value), profiles,
                                               position_sets[weenie.iid]):
                        if did not in classifications:
                            properties = records.get(did)
                            classifications[did] = (classify(properties, did)
                                                    if properties else None)
                            if classifications[did] is not None and properties is not None:
                                category, profession, tier = classifications[did]
                                kinds[did] = {
                                    'category': category,
                                    'profession': profession,
                                    'tier': tier,
                                    'name': names_of(properties, context),
                                }
                        result = classifications[did]
                        if result is None:
                            continue
                        category, profession, tier = result
                        if profession:
                            professions.add(profession)
                        x, y, z = entity.position
                        position = Position(region=region, block_x=block_x,
                                            block_y=block_y, x=x, y=y, z=z)
                        longitude, latitude = lon_lat(position)
                        key = (did, round(longitude, 6), round(latitude, 6))
                        markers.setdefault(key, (region, block_x, block_y,
                                                 longitude, latitude, did,
                                                 category, zone))
        archive.close()
        print('region %d: %d markers so far' % (region, len(markers)),
              file=sys.stderr)
    note_kinds = {}
    for region, block_x, block_y, longitude, latitude, did, category, zone, profession \
            in map_note_rows(client, records):
        if profession:
            professions.add(profession)
        if did not in classifications:
            properties = records.get(did)
            classifications[did] = classify(properties, did) if properties else None
            if classifications[did] is not None and properties is not None:
                cat, prof, tier = classifications[did]
                kinds[did] = {'category': cat, 'profession': prof, 'tier': tier,
                              'name': names_of(properties, context)}
        key = (did, round(longitude, 6), round(latitude, 6))
        markers.setdefault(key, (region, block_x, block_y, longitude, latitude,
                                 did, category, zone))
    print('map notes merged: %d markers' % len(markers), file=sys.stderr)
    rows = sorted(markers.values(), key=lambda row: (row[0], row[1], row[2],
                                                    row[5], row[3], row[4]))
    return {
        'schema': 1,
        'kind': 'resource-markers',
        'count': len(rows),
        'markers': [list(row) for row in rows],
        'kinds': {('%08X' % did): entry for did, entry in sorted(kinds.items())},
        'professions': profession_names(records, professions, context),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    root = Path.home() / 'Developer' / 'Lotro' / 'lotro-data'
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--areas', type=Path, default=root / 'landblock-areas.json')
    parser.add_argument('--output', type=Path, default=root / 'resource-markers.json')
    args = parser.parse_args()
    result = build(args.client, args.areas)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    temp.replace(args.output)
    print('resource markers: %d rows, %d kinds -> %s'
          % (result['count'], len(result['kinds']), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
