"""Mobs as the site's instance builder reads them.

`mobs-raw.json` holds the client's creature records. This module keeps the
classification the site uses (genus, species, sub-species, division, alignment,
class, filter), the localized name with `[...]` marks removed, and the loot
lists — checked against `loot-tables.json`, as Companion's mob loader does.

    python3 -m llb.catalogue.mobs \
        --source ../lotro-data/mobs-raw.json \
        --loot ../lotro-data/loot-tables.json \
        --output ../lotro-data/mobs.json
"""
from __future__ import annotations

import argparse
import json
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


def build(source, loot_path, output, positions_path=None, landblocks_path=None):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))['mobs']
    blocks = (json.loads(Path(landblocks_path).read_text(encoding='utf-8'))['regions']
              if landblocks_path and Path(landblocks_path).is_file() else None)
    places = positions_by_did(positions_path, blocks)
    kinds = {ident: entry['kind'] for ident, entry in
             json.loads(Path(loot_path).read_text(encoding='utf-8'))['tables'].items()}

    def table(value, allowed):
        if not value:
            return None
        return int(value) if kinds.get('%08X' % int(value)) in allowed else None

    mobs = {}
    for ident, properties in raw.items():
        entry = {'id': int(ident, 16), 'name': localized(properties.get('Name')),
                 'genus': genus_codes(properties.get('Agent_Genus')),
                 'species': properties.get('Agent_Species'),
                 'alignment': properties.get('Agent_Alignment'),
                 'class': properties.get('Agent_Class'),
                 'class_filter': properties.get('Agent_ClassificationFilter')}
        if properties.get('Agent_ShowSubspecies'):
            entry['sub_species'] = properties.get('Agent_Subspecies')
        if properties.get('Quest_MonsterDivision'):
            entry['division'] = properties.get('Quest_MonsterDivision')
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
        mobs[ident] = entry

    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'mobs',
              'count': len(mobs), 'mobs': mobs,
              'counts': {'mobs': len(mobs),
                         'with_places': sum(1 for entry in mobs.values() if entry.get('places')),
                         'places': sum(len(entry.get('places') or []) for entry in mobs.values())}}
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
    args = parser.parse_args()
    result = build(args.source, args.loot, args.output, args.positions, args.landblocks)
    counts = result['counts']
    print('mobs: %d, %d with placements, %d placements -> %s'
          % (counts['mobs'], counts['with_places'], counts['places'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
