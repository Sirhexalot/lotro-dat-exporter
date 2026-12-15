"""Housing: the client's house records and the neighbourhood templates.

A house (class 1181) names its address, description, type, value tier, whether
it is premium or a kinship hall, its neighbourhood template (class 1956) and
its characteristic ids. The template carries the homestead's name
(`NeighborhoodTemplate_Name`), its boundaries, initial-instance and rollout
settings, and a house list record (class 1952) whose `HouseList_HouseArray`
names the plots of one neighbourhood. The inventory holds 227 houses, 14
templates and the referenced house lists.

All properties are kept; the catalogue stage decides what it publishes.

    python3 exporters/export_housing.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/inventory-2026-12-09.tsv \
        --output ../lotro-data/housing-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

HOUSE_CLASS = 1181
HOUSE_LIST_CLASS = 1952
TEMPLATE_CLASS = 1956


def inventory_ids(path, wanted):
    found = {value: [] for value in wanted}
    with Path(path).open(encoding='utf-8') as handle:
        for line in handle:
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit() and int(parts[1]) in found:
                found[int(parts[1])].append(parts[0].upper())
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()
    languages = args.languages.split(',')

    ids = inventory_ids(args.inventory, {HOUSE_CLASS, TEMPLATE_CLASS})
    if not ids[HOUSE_CLASS]:
        raise SystemExit('no class-%d house records in %s' % (HOUSE_CLASS, args.inventory))
    houses, errors = read_records(args.client, languages, sorted(ids[HOUSE_CLASS]))
    if errors:
        raise SystemExit('DAT read failed for houses: %s' % errors[0])
    templates = {}
    for row in houses.values():
        if row.get('class_index') != HOUSE_CLASS:
            raise SystemExit('house %s is class %s' % (row.get('id'), row.get('class_index')))
        value = (row.get('properties') or {}).get('House_NeighborhoodTemplate')
        if isinstance(value, int) and value:
            templates['%08X' % value] = True
    clerk, errors = read_records(args.client, languages, sorted(templates))
    if errors:
        raise SystemExit('DAT read failed for neighbourhood templates: %s' % errors[0])
    for ident, row in clerk.items():
        if row.get('class_index') != TEMPLATE_CLASS:
            raise SystemExit('template %s is class %s' % (ident, row.get('class_index')))
    house_list_ids = set()
    for row in clerk.values():
        value = (row.get('properties') or {}).get('NeighborhoodTemplate_HouseList')
        if isinstance(value, int) and value:
            house_list_ids.add('%08X' % value)
    house_lists, errors = read_records(args.client, languages, sorted(house_list_ids))
    if errors:
        raise SystemExit('DAT read failed for neighbourhood house lists: %s' % errors[0])
    for ident, row in house_lists.items():
        if row.get('class_index') != HOUSE_LIST_CLASS:
            raise SystemExit('house list %s is class %s' % (ident, row.get('class_index')))

    result = {'schema': 1, 'kind': 'housing-raw', 'count': len(houses),
              'houses': houses, 'templates': clerk, 'house_lists': house_lists,
              'counts': {'houses': len(houses), 'templates': len(clerk),
                         'house_lists': len(house_lists)}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('housing: %d houses, %d templates, %d house lists -> %s'
          % (len(houses), len(clerk), len(house_lists), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
