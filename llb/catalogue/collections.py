"""Stage 2 for collections: the Collections panel's title sets, one per set.

A set bundles mounts or pets; collecting every piece earns its title. The
catalogue keeps what such a page reads: the set's name, its panel tab, the
pieces (mount or pet skill ids, joining the mount catalogue's variant ids), the
title the treasure grants, rendered from the client's template, and the races
the set is restricted to — the rider size wears the same split the mounts do.

One set per record: the client files the two rider sizes as two sets with the
same name, exactly like a mount's size pair.

    python3 -m llb.catalogue.collections \\
        --source ../lotro-data/collections-raw.json \\
        --titles ../lotro-data/titles-raw.json \\
        --output ../lotro-data/collections.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .names import clean_name
from .titles import localized as render_localized
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
TAB = {1: 'mounts', 2: 'pets'}

# The client's race codes, as the races export reads them.
RACES = {23: 'man', 65: 'elf', 73: 'dwarf', 81: 'hobbit',
         114: 'beorning', 117: 'high-elf', 120: 'stout-axe', 125: 'river-hobbit'}


def clean_all(value):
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


def race_keys(properties):
    """`Usage_RequiredRaces` as race keys; absent when the set has no restriction."""
    codes = properties.get('Usage_RequiredRaces')
    if not isinstance(codes, list):
        return None
    keys = [RACES.get(code) for code in codes if isinstance(code, int) and code]
    keys = [key for key in keys if key]
    return keys or None


def titles_of(treasure, title_records):
    """The title a set's treasure grants, rendered; empty when none is named."""
    rows = []
    array = (treasure.get('properties') or {}).get('QuestTreasure_FixedTitleArray')
    for code in array if isinstance(array, list) else []:
        record = title_records.get('%08X' % code) if isinstance(code, int) else None
        if not record:
            continue
        name = render_localized(record.get('Title_String'))
        if name and name not in rows:
            rows.append(name)
    return rows


def build(source, titles_path, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    records = raw.get('collections') or {}
    title_records = {}
    if titles_path and Path(titles_path).is_file():
        title_records = json.loads(Path(titles_path).read_text(encoding='utf-8')).get('titles') or {}

    rows = []
    for ident, record in sorted(records.items()):
        properties = record.get('properties') or {}
        name = clean_all(properties.get('Collection_Name'))
        if not name:
            continue
        pieces = [code for code in (properties.get('Collection_DID_PieceList') or [])
                  if isinstance(code, int)]
        treasure = properties.get('Collection_TreasureDID')
        titles = titles_of((raw.get('treasures') or {}).get('%08X' % treasure, {})
                           if isinstance(treasure, int) else {}, title_records)
        entry = {'id': int(ident, 16),
                 'name': name,
                 'tab': TAB.get(properties.get('Collection_Category'), 'other'),
                 'pieces': pieces}
        if titles:
            entry['titles'] = titles
        races = race_keys(properties)
        if races:
            entry['races'] = races
        rows.append(entry)

    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'collections',
              'count': len(rows),
              'counts': {'collections': len(rows),
                         'mounts': sum(1 for entry in rows if entry['tab'] == 'mounts'),
                         'pets': sum(1 for entry in rows if entry['tab'] == 'pets'),
                         'pieces': sum(len(entry['pieces']) for entry in rows),
                         'titled': sum(1 for entry in rows if entry.get('titles')),
                         'race_limited': sum(1 for entry in rows if entry.get('races'))},
              'collections': rows}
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
    parser.add_argument('--source', type=Path, default=data / 'collections-raw.json')
    parser.add_argument('--titles', type=Path, default=data / 'titles-raw.json')
    parser.add_argument('--output', type=Path, default=data / 'collections.json')
    args = parser.parse_args()
    result = build(args.source, args.titles, args.output)
    counts = result['counts']
    print('collections: %d (%d mounts, %d pets, %d pieces, %d with a title) -> %s'
          % (result['count'], counts['mounts'], counts['pets'], counts['pieces'],
             counts['titled'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
