"""Item stat bonuses and their curves from the client records.

Every item record carries its bonuses in `Mod_Array`: the modified property
(stat), the operator, an optional level range and the progression whose value at
the item's level is the number the game shows. Armour comes from the separate
`Item_Armor_Value_Lookup_Table`.

Two limits of the old lore-based export are kept on purpose, so the site data
does not change while the source does: a bonus is written only when it is a plain
addition (operator 7, no level range, no description override) and the value is
evaluated from the linear curve only. Ranged bonuses, overridden descriptions and
non-linear curves stay `None`/absent here and are a separate decision.

    python3 exporters/export_item_stats.py \
        --items-raw ../lotro-data/items-raw.jsonl \
        --items-meta ../lotro-data/items-meta.json \
        --progressions ../lotro-data/progressions.json \
        --stats ../lotro-data/stats.json \
        --output ../lotro-data/item-stats.json
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')


def linear_curves(progressions_path: Path) -> dict[str, list[list[float]]]:
    data = json.loads(progressions_path.read_text(encoding='utf-8'))
    kinds = data.get('kinds') or {}
    return {ident: [[float(x), float(y)] for x, y in points]
            for ident, points in (data.get('progressions') or {}).items()
            if kinds.get(ident) == 'linear'}


def value_at(curve, level):
    """The old export's interpolation: nearest end outside, else linear, rounded."""
    if not curve:
        return None
    if level <= curve[0][0]:
        value = curve[0][1]
    elif level >= curve[-1][0]:
        value = curve[-1][1]
    else:
        value = curve[-1][1]
        for (x1, y1), (x2, y2) in zip(curve, curve[1:]):
            if x1 <= level <= x2:
                span = x2 - x1 or 1
                value = y1 + (y2 - y1) * (level - x1) / span
                break
    return int(round(value))


def stats_by_property(stats_path: Path) -> dict[int, dict]:
    return {entry['id']: entry
            for entry in json.loads(stats_path.read_text(encoding='utf-8'))['stats']}


def plain_bonuses(props):
    """(legacy key, progression id) of the visible bonus mods, in record order."""
    for mod in props.get('Mod_Array') or []:
        if mod.get('Mod_Op') != 7:
            continue
        if mod.get('Mod_ProgressionFloor') is not None \
                or mod.get('Mod_ProgressionCeiling') is not None:
            continue
        if mod.get('Mod_DescriptionOverride'):
            continue
        progression = mod.get('Mod_Progression')
        if progression is None:
            continue
        yield mod.get('Mod_Modified'), int(progression)


def build(raw_path: Path, meta_path: Path, progressions_path: Path,
          stats_path: Path) -> dict:
    meta = {entry['id']: entry
            for entry in json.loads(meta_path.read_text(encoding='utf-8'))['items']}
    stats = stats_by_property(stats_path)
    linear = linear_curves(progressions_path)

    items = {}
    with raw_path.open(encoding='utf-8') as handle:
        for line in handle:
            row = json.loads(line)
            ident = int(row['id'], 16)
            entry = meta.get(ident)
            if entry is None:
                continue
            props = row.get('properties') or {}
            level = entry.get('item_level') or props.get('Item_Level') or 0
            values, curves = [], []
            for property_id, progression in plain_bonuses(props):
                definition = stats.get(property_id)
                key = (definition or {}).get('legacy_key')
                if not key:
                    continue
                values.append([key, value_at(linear.get('%08X' % progression), level)
                               if level else None])
                curves.append([key, progression])
            armour_value = props.get('Item_Armor_Value')
            armour_table = props.get('Item_Armor_Value_Lookup_Table')
            if armour_value and armour_value > 0 and armour_table:
                progression = int(armour_table)
                values.append(['ARMOUR', value_at(linear.get('%08X' % progression), level)
                               if level else None])
                curves.append(['ARMOUR', progression])
            if not values:
                continue
            items['%08X' % ident] = {'item_level': level, 'stats': values,
                                     'curves': curves}

    labels = {}
    for language in LANGUAGES:
        labels[language] = {definition['legacy_key']: (definition.get('names') or {})
                            .get(language) or definition.get('legacy_name')
                            for definition in stats.values()
                            if definition.get('legacy_key')}
        labels[language] = {key: text for key, text in labels[language].items() if text}

    created = datetime.now(timezone.utc).isoformat(timespec='seconds')
    return {
        'schema': SCHEMA,
        'kind': 'item-stats',
        'created_utc': created,
        'count': len(items),
        'manifest': {
            'created_utc': created,
            'source': 'DAT item records (Mod_Array), root item levels, linear curves',
            'items_with_stats': len(items),
            'stat_keys': len({row[0] for item in items.values() for row in item['stats']}),
        },
        'labels': labels,
        'items': items,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    root = Path.home() / 'Developer' / 'Lotro' / 'lotro-data'
    parser.add_argument('--items-raw', type=Path, default=root / 'items-raw.jsonl')
    parser.add_argument('--items-meta', type=Path, default=root / 'items-meta.json')
    parser.add_argument('--progressions', type=Path, default=root / 'progressions.json')
    parser.add_argument('--stats', type=Path, default=root / 'stats.json')
    parser.add_argument('--output', type=Path, default=root / 'item-stats.json')
    args = parser.parse_args()
    result = build(args.items_raw, args.items_meta, args.progressions, args.stats)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('item stats: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
