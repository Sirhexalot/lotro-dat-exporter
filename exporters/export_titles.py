"""Titles: the client's title records with names, category and description.

Every record of the client's title class (1470 in the inventory, 3,146 records)
carries the displayed title string, its category, description, exclusion group,
priority and icon. This is the data behind Companion's `titles.xml` and its
labels.

    python3 exporters/export_titles.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ../lotro-data/titles-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

TITLE_CLASS = 1470
FIELDS = ('Title_String', 'Title_Category', 'Title_Description',
          'Title_Exclusion_Group', 'Title_Priority', 'Title_Icon')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()
    ids = []
    with args.inventory.open(encoding='utf-8') as handle:
        for line in handle:
            parts = line.split()
            if len(parts) >= 2 and int(parts[1]) == TITLE_CLASS:
                ids.append(parts[0].upper())
    ids.sort()
    if not ids:
        raise SystemExit('no title records in %s' % args.inventory)
    records, errors = read_records(args.client, args.languages.split(','), ids)
    if errors:
        raise SystemExit('DAT read failed: %s' % errors[0])
    titles = {}
    for ident, row in records.items():
        properties = row.get('properties') or {}
        titles[ident] = {name: properties[name] for name in FIELDS
                         if name in properties}
    result = {'schema': 1, 'kind': 'titles-raw', 'count': len(titles),
              'titles': titles}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('titles: %d -> %s' % (len(titles), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
