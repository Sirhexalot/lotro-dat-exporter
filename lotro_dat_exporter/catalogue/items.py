"""Stage 2 for items: the client item export as a neutral, readable catalogue.

The client export already carries every item and its set membership; this
module only renames the compact keys and keeps every value. Names and
descriptions stay per language in one file, because an item's numbers do not
depend on the language.

Field names are readable on purpose (`min_level`, `weapon_type`,
`scaling_min_level`). Consumers keep their own output format.

    python3 -m lotro_dat_exporter.catalogue.items \
        --source ~/Developer/Lotro/lotro-data/items-2026-11-08/items.json \
        --output ~/.cache/llb-catalogue
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SCHEMA = 1

# compact export key -> readable catalogue key
FIELDS = {
    'n': 'name',
    'q': 'quality',
    'l': 'item_level',
    'ml': 'min_level',
    'c': 'category',
    's': 'slot',
    'at': 'armour_type',
    'wt': 'weapon_type',
    'dt': 'damage_type',
    'ic': 'icon',
    'ar': 'armour',
    'dps': 'dps',
    'dmg': 'max_damage',
    'spd': 'weapon_speed',
    'b': 'bind_mode',
    'u': 'unique',
    'x': 'scalable',
    'm': 'stats',
    'd': 'description',
    'set': 'set_id',
    'sm': 'scaling_min_level',
    'sx': 'scaling_max_level',
    'rc': 'required_class',
    'rp': 'required_profession',
    'es': 'essence_slots',
    'xl': 'max_level',
}
SOURCE_KEYS = {readable: compact for compact, readable in FIELDS.items()}


def item_to_catalogue(record):
    out = {}
    for compact, readable in FIELDS.items():
        if compact in record:
            out[readable] = record[compact]
    return out


def item_to_source(record):
    """Reverse for round-trip checks and tools that still read the export."""
    out = {}
    for readable, compact in SOURCE_KEYS.items():
        if readable in record:
            out[compact] = record[readable]
    return out


def build(source, output):
    source = Path(source)
    raw = json.loads(source.read_text(encoding='utf-8'))
    items = raw.get('items') or {}
    catalogue = {
        'schema': SCHEMA,
        'kind': 'items',
        'count': len(items),
        'source_manifest': raw.get('manifest') or {},
        'items': {ident: item_to_catalogue(record) for ident, record in items.items()},
    }
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    target = output / 'items.json'
    temp = target.with_name(target.name + '.new')
    with temp.open('w', encoding='utf-8') as handle:
        json.dump(catalogue, handle, ensure_ascii=False, separators=(',', ':'))
        handle.write('\n')
    temp.replace(target)
    write_edges(catalogue, output)
    return catalogue


def write_edges(catalogue, output):
    """Item edges that the item export evidences itself.

    One direction, every edge names its source field. `requires_level` and
    `requires_class` come from `ml`/`rc`, `part_of` from the set membership.
    Source edges (`sold_by`, `bartered_for`, `dropped_in`) and `grants` need the
    vendor, barter, chest and title stages.
    """
    rows = []
    for ident in sorted(catalogue['items']):
        entry = catalogue['items'][ident]
        source = {'type': 'item', 'id': ident}
        level = entry.get('min_level')
        if isinstance(level, int) and level > 0:
            rows.append({'from': source,
                         'to': {'type': 'level', 'id': str(level)},
                         'kind': 'requires_level',
                         'attributes': {},
                         'source': 'ml'})
        required = entry.get('required_class')
        if required:
            rows.append({'from': source,
                         'to': {'type': 'class', 'id': required},
                         'kind': 'requires_class',
                         'attributes': {},
                         'source': 'rc'})
        set_id = entry.get('set_id')
        if set_id:
            rows.append({'from': source,
                         'to': {'type': 'set', 'id': str(set_id)},
                         'kind': 'part_of',
                         'attributes': {},
                         'source': 'set'})
    target = Path(output) / 'item-edges.json'
    temp = target.with_name(target.name + '.new')
    with temp.open('w', encoding='utf-8') as handle:
        json.dump({'schema': SCHEMA, 'kind': 'item-edges', 'count': len(rows),
                   'vocabulary': ['prerequisite', 'reward', 'grants', 'ingredient',
                                  'result', 'member_of', 'sold_by', 'bartered_for',
                                  'dropped_in', 'detects', 'located_in', 'part_of',
                                  'same_as', 'requires_class', 'requires_level'],
                   'edges': rows}, handle, ensure_ascii=False, separators=(',', ':'))
        handle.write('\n')
    temp.replace(target)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/items-2026-11-08/items.json')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / '.cache/llb-catalogue')
    args = parser.parse_args()
    catalogue = build(args.source, args.output)
    print('items: %d -> %s' % (catalogue['count'], args.output / 'items.json'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
