"""Stage 2 for items: the client item export as a neutral, readable catalogue.

The client export already carries every item and its set membership; this
module only renames the compact keys and keeps every value. Names and
descriptions stay per language in one file, because an item's numbers do not
depend on the language.

Field names are readable on purpose (`min_level`, `weapon_type`,
`scaling_min_level`). Consumers keep their own output format.

    python3 -m llb.catalogue.items \
        --source ~/Developer/Lotro/lotro-data/items-2026-12-07/items.json \
        --output ~/.cache/llb-catalogue
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .edges import vocabulary
from .names import clean_name
from .. import __version__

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
    'val': 'value',
    'icb': 'icon_background',
    'ics': 'icon_shadow',
    'icu': 'icon_underlay',
    'iclass': 'item_class',
}
SOURCE_KEYS = {readable: compact for compact, readable in FIELDS.items()}


def item_to_catalogue(record, item_class_names=None):
    out = {}
    for compact, readable in FIELDS.items():
        if compact in record:
            out[readable] = record[compact]
    if item_class_names and record.get('iclass') in item_class_names:
        out['item_class_label'] = item_class_names[record['iclass']]
    return out


def item_to_source(record):
    """Reverse for round-trip checks and tools that still read the export."""
    out = {}
    for readable, compact in SOURCE_KEYS.items():
        if readable in record:
            out[compact] = record[readable]
    return out


def build(source, output, enums_path=None):
    source = Path(source)
    raw = json.loads(source.read_text(encoding='utf-8'))
    items = raw.get('items') or {}
    class_names = {}
    if enums_path and Path(enums_path).is_file():
        table = (json.loads(Path(enums_path).read_text(encoding='utf-8')).get('ItemClass') or {})
        for code, labels in table.items():
            labels = labels if isinstance(labels, dict) else {}
            cleaned = {lang: clean_name(labels.get(lang), lang)
                       for lang in ('de', 'en', 'fr') if labels.get(lang)}
            if cleaned:
                class_names[int(code)] = cleaned
    catalogue = {
        'schema': SCHEMA,
        'generator_version': __version__,
        'kind': 'items',
        'count': len(items),
        'source_manifest': raw.get('manifest') or {},
        'items': {ident: item_to_catalogue(record, class_names)
                  for ident, record in items.items()},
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
    write_variants(catalogue, output)
    return catalogue


def same_as_groups(items):
    """Groups items by primary name, category and slot.

    The primary name is the first non-empty value in DE, EN, FR order. This
    intentionally groups by one primary name, not by agreement across all
    three languages; missing translations do not prevent grouping. The lowest
    id represents the group; every other member points at it.
    """
    groups = {}
    for ident in sorted(items):
        entry = items[ident]
        name = entry.get('name') or {}
        primary = next((name.get(lang) for lang in ('de', 'en', 'fr')
                        if name.get(lang)), None)
        if not primary:
            continue
        groups.setdefault((primary, entry.get('category'),
                           entry.get('slot')), []).append(ident)
    return groups


def display_name(name):
    """Normalize a localized display name the same way the website does."""
    import re
    value = str(name or '').replace('\\q', '"').replace('\u00a0', ' ')
    value = re.sub(r'\[[A-Za-z]{1,4}\]', '', value).strip('[]')
    return re.sub(r'\s+', ' ', value).strip().casefold()


def item_variant_groups(items, language):
    """Website display aid only, not an edge, equivalence, or ER fact.

    Groups follow the website's localized-name picker and intentionally ignore
    category and slot. Items without a name in this language are not included.
    """
    groups = {}
    for ident in sorted(items):
        names = items[ident].get('name') or {}
        name = display_name(names.get(language))
        if name:
            groups.setdefault(name, []).append(ident)
    return {members[0]: members for members in groups.values() if len(members) > 1}


def write_variants(catalogue, output):
    """Write localized display groups, never as edges or ER facts."""
    output = Path(output)
    result = {}
    for language in ('de', 'en', 'fr'):
        groups = item_variant_groups(catalogue['items'], language)
        document = {'schema': SCHEMA, 'kind': 'item-variants',
                    'language': language, 'groups': groups}
        target = output / ('item-variants-%s.json' % language)
        temp = target.with_name(target.name + '.new')
        with temp.open('w', encoding='utf-8') as handle:
            json.dump(document, handle, ensure_ascii=False, separators=(',', ':'))
            handle.write('\n')
        temp.replace(target)
        result[language] = groups
    return result


def write_edges(catalogue, output):
    """Item edges that the item export evidences itself.

    One direction, every edge names its source field. `requires_level` and
    `requires_class` come from `ml`/`rc`, `member_of` from the set membership,
    `same_as` from name, category and slot. Source edges (`sold_by`,
    `bartered_for`, `dropped_in`) need the vendor, barter and chest stages.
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
        for key in [part.strip() for part in str(required or '').split(';')
                    if part.strip()]:
            rows.append({'from': source,
                         'to': {'type': 'class', 'id': key},
                         'kind': 'requires_class',
                         'attributes': {},
                         'source': 'rc'})
        set_id = entry.get('set_id')
        if set_id:
            rows.append({'from': source,
                         'to': {'type': 'set', 'id': '%08X' % (int(set_id) & 0xffffffff)},
                         'kind': 'member_of',
                         'attributes': {},
                         'source': 'set'})
    for members in same_as_groups(catalogue['items']).values():
        representative = members[0]
        for ident in members[1:]:
            rows.append({'from': {'type': 'item', 'id': ident},
                         'to': {'type': 'item', 'id': representative},
                         'kind': 'same_as',
                         'attributes': {},
                         'source': 'n'})
    target = Path(output) / 'item-edges.json'
    temp = target.with_name(target.name + '.new')
    with temp.open('w', encoding='utf-8') as handle:
        json.dump({'schema': SCHEMA, 'generator_version': __version__, 'kind': 'item-edges', 'count': len(rows),
                   'vocabulary': vocabulary(),
                   'edges': rows}, handle, ensure_ascii=False, separators=(',', ':'))
        handle.write('\n')
    temp.replace(target)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/items-2026-12-07/items.json')
    parser.add_argument('--enums', type=Path, default=None,
                        help='enum-names.json, for the item class labels')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / '.cache/llb-catalogue')
    args = parser.parse_args()
    catalogue = build(args.source, args.output, args.enums)
    print('items: %d -> %s' % (catalogue['count'], args.output / 'items.json'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
