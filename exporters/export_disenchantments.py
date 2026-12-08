"""Disenchanting: what each item yields when it is disenchanted.

Every item record can carry `Item_Disenchant_Component_Result` with
`Item_Disenchant_Value`, or a trophy list (`Item_Disenchant_Trophy_List`). This
is the data behind Companion's `disenchantments.xml`.

    python3 exporters/export_disenchantments.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ../lotro-data/disenchantments-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

ITEM_CLASSES = (794, 795, 796, 797, 798, 799, 802, 803, 804, 805, 815, 1722,
                2097, 2814, 3663, 3924, 4178)
FIELDS = ('Name', 'Item_Disenchant_Value', 'Item_Disenchant_Component_Result',
          'Item_Disenchant_Trophy_List')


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
            if len(parts) >= 2 and int(parts[1]) in ITEM_CLASSES:
                ids.append(parts[0].upper())
    ids.sort()
    if not ids:
        raise SystemExit('no items in %s' % args.inventory)
    records, errors = read_records(args.client, args.languages.split(','), ids)
    if errors:
        raise SystemExit('DAT read failed: %s' % errors[0])
    entries = {}
    for ident, row in records.items():
        properties = row.get('properties') or {}
        value = properties.get('Item_Disenchant_Value') or 0
        result = properties.get('Item_Disenchant_Component_Result') or 0
        trophy = properties.get('Item_Disenchant_Trophy_List') or 0
        if not ((value and result) or trophy):
            continue
        entry = {'id': int(ident, 16), 'name': properties.get('Name')}
        if value and result:
            entry['value'] = value
            entry['result'] = result
        if trophy:
            entry['trophy_list'] = trophy
        entries[ident] = entry
    result = {'schema': 1, 'kind': 'disenchantments-raw', 'count': len(entries),
              'items': entries}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('disenchantments: %d items -> %s' % (len(entries), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
