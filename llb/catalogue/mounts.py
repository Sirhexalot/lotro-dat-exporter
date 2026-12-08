"""Stage 2 for mounts: mount skills as collectible mounts, one entry per mount.

The raw export lists 688 skills on the 08.12.2026 client, but a player does not
collect 688 mounts. Two things decide the shape:

* The 19 war-steed skills (`Skill_Warsteed…` properties, no collection fields)
  are not collectible mounts and are left out.
* A mount that exists for both rider sizes has two skill records, one per size.
  They are linked by `Skill_MountRacialConversionAnalog`, in both directions for
  every entry; that link, not the name, is the grouping. Names do not work:
  "Yule Festival Pony" occurs in two different pairs, and in 76 pairs the two
  sizes carry different names ("Brauner" / "Braunes Pony").

The pair is the collectible; `variants` keeps both records with their own name,
description, model and icon. Which one is the pony comes from the English name;
the game has no property for it, and a pair that names one size names the other
by complement. A goat that names no size stays unlabelled rather than guessed.

The entry's displayed name is the tall-rider variant's name, so "Brauner" shows
instead of "Braunes Pony". Both names stay in `variants`.

    python3 -m llb.catalogue.mounts \
        --source ../lotro-data/mounts-raw.json \
        --output ../lotro-data/mounts.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .names import clean_name
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
WARSTEED = 'Skill_Warsteed'


def localized(value):
    """A client text in all three languages, cleaned the way the site shows it."""
    if not isinstance(value, dict):
        return None
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    default = value.get('value')
    result = {}
    for language in LANGUAGES:
        text = clean_name(texts.get(language) or default or '', language)
        result[language] = text or None
    return result if any(result.values()) else None


def is_warsteed(properties):
    return any(name.startswith(WARSTEED) for name in properties)


def size_of(name):
    """'pony', 'horse' or None, from the English name.

    Only the name is read, in English only. Descriptions are unusable: the
    Redhorn goats say "no horse could go", and German calls both sizes "Pferd"
    ("Pferd der Nacht"). A name that says nothing stays unlabelled.
    """
    text = ((name or {}).get('en') or '').lower()
    if 'pony' in text:
        return 'pony'
    if 'horse' in text:
        return 'horse'
    return None


def variant(ident, properties):
    name = localized(properties.get('Skill_Name'))
    description = localized(properties.get('Skill_Desc'))
    entry = {'id': int(ident, 16),
             'size': size_of(name),
             'name': name}
    if description:
        entry['description'] = description
    for field, key in (('Collection_Piece_DisplayEntDID', 'model'),
                       ('Skill_Icon', 'icon')):
        value = properties.get(field)
        if isinstance(value, int) and value:
            entry[key] = value
    return entry


def groups(records):
    """Skill ids per collectible, through the symmetric size link."""
    ids = [ident for ident, row in records.items()
           if not is_warsteed(row.get('properties') or {})]
    parent = {ident: ident for ident in ids}

    def find(ident):
        while parent[ident] != ident:
            parent[ident] = parent[parent[ident]]
            ident = parent[ident]
        return ident

    def union(left, right):
        left, right = find(left), find(right)
        if left != right:
            parent[right] = left

    decimal = {int(ident, 16): ident for ident in ids}
    for ident in ids:
        partner = (records[ident].get('properties') or {}).get(
            'Skill_MountRacialConversionAnalog')
        other = decimal.get(partner) if isinstance(partner, int) else None
        if other is not None:
            union(ident, other)

    found = {}
    for ident in ids:
        found.setdefault(find(ident), []).append(ident)
    return [sorted(group) for group in found.values()]


def supplement(variants):
    """Settle the sizes of one pair.

    Two variants that both carry the same word are not two horses: "Steed of
    the Horse-lords" and "Hobby-horse" name the mount, not its size, so the
    word says nothing there and the label is dropped. A pair that names one
    size names the other by complement.
    """
    sizes = [entry['size'] for entry in variants]
    if len(sizes) > 1 and len(set(sizes)) == 1 and sizes[0] is not None:
        for entry in variants:
            entry['size'] = None
        return
    if sizes.count('pony') and None in sizes and 'horse' not in sizes:
        for entry in variants:
            if entry['size'] is None:
                entry['size'] = 'horse'


def primary(variants):
    """The tall-rider variant carries the entry's name; same name, first entry."""
    for entry in variants:
        if entry['size'] != 'pony':
            return entry
    return variants[0]


def collectible(ids, records):
    properties = [(ident, records[ident].get('properties') or {}) for ident in ids]
    variants = [variant(ident, values) for ident, values in properties]
    supplement(variants)
    lead = primary(variants)
    first = properties[0][1]

    entry = {'id': min(int(ident, 16) for ident, _ in properties),
             'name': lead.get('name'),
             'hidden': all(values.get('Collection_Hide_Entry') != 0
                           for _, values in properties),
             'store': any(values.get('Collection_Webstore_Item') not in (None, 0)
                          for _, values in properties),
             'variants': variants}
    source = localized(first.get('Collection_Piece_SourceDesc'))
    if source:
        entry['source'] = source
    icon = next((item['icon'] for item in variants if item.get('icon')), None)
    if icon:
        entry['icon'] = icon
    description = lead.get('description') or next(
        (item.get('description') for item in variants if item.get('description')), None)
    if description:
        entry['description'] = description
    return entry


def build(source, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    records = raw.get('mounts') or {}
    found = groups(records)
    rows = [collectible(ids, records) for ids in found]
    rows.sort(key=lambda entry: entry['id'])
    visible = sum(1 for entry in rows if not entry['hidden'])
    kept = sum(len(group) for group in found)
    result = {
        'schema': SCHEMA,
        'generator_version': __version__,
        'kind': 'mounts',
        'count': len(rows),
        'counts': {
            'collectibles': len(rows),
            'visible': visible,
            'hidden': len(rows) - visible,
            'variants': kept,
            'singles': sum(1 for entry in rows if len(entry['variants']) == 1),
            'pairs': sum(1 for entry in rows if len(entry['variants']) == 2),
            'warsteed_skipped': len(records) - kept,
        },
        'mounts': rows,
    }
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
    parser.add_argument('--source', type=Path, default=data / 'mounts-raw.json')
    parser.add_argument('--output', type=Path, default=data / 'mounts.json')
    args = parser.parse_args()
    result = build(args.source, args.output)
    counts = result['counts']
    print('mounts: %d collectibles (%d visible, %d hidden) from %d skills '
          '(%d war-steeds left out) -> %s'
          % (result['count'], counts['visible'], counts['hidden'],
             counts['variants'] + counts['warsteed_skipped'],
             counts['warsteed_skipped'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
