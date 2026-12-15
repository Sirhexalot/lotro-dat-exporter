"""Mobs as the site's instance builder reads them.

`mobs-raw.json` holds the client's creature records. This module keeps the
classification the site uses (genus, species, sub-species, division, alignment,
class, filter) both as client codes and as localized enum labels, the localized
name with `[...]` marks removed, the gender carried by the name markup, the
faction the creature raises, the trophy flag and the loot lists — checked
against `loot-tables.json`, as Companion's mob loader does.

    python3 -m llb.catalogue.mobs \
        --source ../lotro-data/mobs-raw.json \
        --loot ../lotro-data/loot-tables.json \
        --output ../lotro-data/mobs.json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')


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


def localized(value):
    if not isinstance(value, dict):
        return {lang: None for lang in LANGUAGES}
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    default = value.get('value')
    return {lang: remove_marks((texts.get(lang) or default or '').strip(' \t\r\n')
                               or None)
            for lang in LANGUAGES}


def genus_codes(mask):
    """The client stores the genus as a flag mask; bit n is the entry code n."""
    mask = int(mask or 0)
    return [code for code in range(1, 33) if mask & (1 << (code - 1))]


def positions_by_did(positions_path, blocks):
    """Every recorded placement per creature id, with the landblock's area."""
    found = {}
    if not positions_path or not Path(positions_path).is_file():
        return found
    with Path(positions_path).open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            did = row.pop('did')
            area = (blocks.get(str(row['region'])) or {}).get(
                '%d,%d' % (row['block_x'], row['block_y'])) if blocks else None
            if area:
                row['area_id'] = area
            found.setdefault(did, []).append(row)
    return found


def gender_of(value):
    """Gender from the client's grammar tag at the end of the English name."""
    if not isinstance(value, dict):
        return None
    en = ((value.get('texts') or {}).get('en') or value.get('value') or '')
    tags = re.findall(r'\[([A-Za-z]+)\]', en)
    if not tags:
        return None
    tag = tags[-1].lower()
    if 'f' in tag:
        return 'female'
    if 'm' in tag:
        return 'male'
    return None


def build(source, loot_path, output, positions_path=None, landblocks_path=None,
          enums_path=None, factions_path=None, geo_areas_path=None):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))['mobs']
    blocks = (json.loads(Path(landblocks_path).read_text(encoding='utf-8'))['regions']
              if landblocks_path and Path(landblocks_path).is_file() else None)
    places = positions_by_did(positions_path, blocks)
    kinds = {ident: entry['kind'] for ident, entry in
             json.loads(Path(loot_path).read_text(encoding='utf-8'))['tables'].items()}
    enums = {}
    if enums_path and Path(enums_path).is_file():
        enums = json.loads(Path(enums_path).read_text(encoding='utf-8'))
    factions = {}
    if factions_path and Path(factions_path).is_file():
        factions = json.loads(Path(factions_path).read_text(encoding='utf-8')).get('factions') or {}
    area_names = {}
    if geo_areas_path and Path(geo_areas_path).is_file():
        geo = json.loads(Path(geo_areas_path).read_text(encoding='utf-8'))
        for bucket in ('areas', 'dungeons'):
            for key, row in (geo.get(bucket) or {}).items():
                if isinstance(row, dict):
                    area_names[int(key)] = row.get('name')

    def enum_label(table, code):
        if code is None:
            return None
        row = (enums.get(table) or {}).get(str(code))
        if not isinstance(row, dict):
            return None
        labels = {lang: remove_marks(row.get(lang)) for lang in LANGUAGES if row.get(lang)}
        return labels or None

    def code_label(code, table):
        labels = enum_label(table, code)
        return {'code': code, 'name': labels} if labels else None

    def table(value, allowed):
        if not value:
            return None
        return int(value) if kinds.get('%08X' % int(value)) in allowed else None

    mobs = {}
    for ident, properties in raw.items():
        genus = genus_codes(properties.get('Agent_Genus'))
        entry = {'id': int(ident, 16), 'name': localized(properties.get('Name')),
                 'genus': genus,
                 'species': properties.get('Agent_Species'),
                 'alignment': properties.get('Agent_Alignment'),
                 'class': properties.get('Agent_Class'),
                 'class_filter': properties.get('Agent_ClassificationFilter')}
        genus_labels = [row for code in genus
                        for row in [code_label(code, 'Genus')] if row]
        if genus_labels:
            entry['genus_labels'] = genus_labels
        for field, enum_table, key in (('Agent_Species', 'Species', 'species_label'),
                                       ('Agent_Alignment', 'Alignment', 'alignment_label'),
                                       ('Agent_Class', 'CharacterClass', 'class_label'),
                                       ('Agent_ClassificationFilter', 'ClassificationFilter',
                                        'class_filter_label')):
            value = code_label(properties.get(field), enum_table)
            if value:
                entry[key] = value
        if properties.get('Agent_ShowSubspecies'):
            entry['sub_species'] = properties.get('Agent_Subspecies')
            value = code_label(properties.get('Agent_Subspecies'), 'SubSpecies')
            if value:
                entry['sub_species_label'] = value
        if properties.get('Quest_MonsterDivision'):
            entry['division'] = properties.get('Quest_MonsterDivision')
        gender = gender_of(properties.get('Name'))
        if gender:
            entry['gender'] = gender
        entry['trophies'] = bool(properties.get('LootGen_GeneratesTrophies'))
        faction_value = properties.get('Reputation_PositiveFaction')
        if isinstance(faction_value, int) and faction_value:
            faction_id = '%08X' % (faction_value & 0xffffffff)
            faction = factions.get(faction_id) or {}
            entry['faction'] = {'id': faction_id,
                                'name': faction.get('name')}
        barter = table(properties.get('LootGen_BarterTrophyList'), {'trophyList'})
        reputation = table(properties.get('LootGen_ReputationTrophyList'),
                           {'trophyList'})
        treasure = table(properties.get('LootGen_TreasureList_Override'),
                         {'treasureList'})
        trophy = table(properties.get('LootGen_TrophyList_Override'), {'trophyList'})
        if barter or reputation or treasure or trophy:
            loot = {'generates_trophy': bool(properties.get('LootGen_GeneratesTrophies')),
                    'remote_lootable': bool(properties.get('Loot_IsRemoteLootable'))}
            if barter:
                loot['barter_trophy_list'] = barter
            if reputation:
                loot['reputation_trophy_list'] = reputation
            if treasure:
                loot['treasure_list'] = treasure
            if trophy:
                loot['trophy_list'] = trophy
            entry['loot'] = loot
        recorded = places.get(ident) or places.get(str(int(ident, 16))) or []
        if recorded:
            entry['places'] = recorded
            area_ids = sorted({place['area_id'] for place in recorded
                               if isinstance(place.get('area_id'), int)
                               and place.get('area_id')})
            if area_ids:
                entry['areas'] = [{'id': area_id, 'name': area_names.get(area_id)}
                                  for area_id in area_ids]
        mobs[ident] = entry

    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'mobs',
              'count': len(mobs), 'mobs': mobs,
              'counts': {'mobs': len(mobs),
                         'with_places': sum(1 for entry in mobs.values() if entry.get('places')),
                         'with_areas': sum(1 for entry in mobs.values() if entry.get('areas')),
                         'places': sum(len(entry.get('places') or []) for entry in mobs.values()),
                         'with_labels': sum(1 for entry in mobs.values()
                                            if entry.get('species_label')),
                         'female': sum(1 for entry in mobs.values() if entry.get('gender') == 'female'),
                         'male': sum(1 for entry in mobs.values() if entry.get('gender') == 'male'),
                         'with_faction': sum(1 for entry in mobs.values() if entry.get('faction'))}}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--source', type=Path, default=data / 'mobs-raw.json')
    parser.add_argument('--loot', type=Path, default=data / 'loot-tables.json')
    parser.add_argument('--output', type=Path, default=data / 'mobs.json')
    parser.add_argument('--positions', type=Path, default=None,
                        help='positions.jsonl of the same export, for the placements')
    parser.add_argument('--landblocks', type=Path, default=None,
                        help='landblock-areas.json, for the area of a placement')
    parser.add_argument('--enums', type=Path, default=None,
                        help='enum-names.json, for the classification labels')
    parser.add_argument('--factions', type=Path, default=None,
                        help='factions.json of the same build, for the faction name')
    parser.add_argument('--geo-areas', type=Path, default=None,
                        help='geo-areas.json, for localized area names of mob places')
    args = parser.parse_args()
    result = build(args.source, args.loot, args.output, args.positions, args.landblocks,
                   enums_path=args.enums, factions_path=args.factions,
                   geo_areas_path=args.geo_areas)
    counts = result['counts']
    print('mobs: %d, %d with placements, %d placements -> %s'
          % (counts['mobs'], counts['with_places'], counts['places'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
