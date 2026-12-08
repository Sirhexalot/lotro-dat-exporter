"""Stage 1 for containers: the item records that carry loot, plus their effects.

Containers are items of the classes 794 (gameplay containers), 2814 (packages)
and 796 (items with loot tables or relics). Only records with container
properties are kept; the usage effects are dumped for their discovery treasure
list.

    python3 exporters/export_containers.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ../lotro-data/containers-raw.json
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

CONTAINER_CLASSES = (794, 796, 2814)
CONTAINER_PROPERTIES = (
    'PackageItem_FilteredTrophyTableTemplate',
    'PackageItem_Freep_WeightedTreasureTableID',
    'PackageItem_TrophyListTemplate',
    'LootGen_FilteredTrophyTable', 'LootGen_FilteredTrophyTable2',
    'LootGen_FilteredTrophyTable3', 'LootGen_TrophyList_Override',
    'LootGen_BarterTrophyList', 'LootGen_TreasureList_Override',
    'LootGen_CustomSkirmishLootLookupTable',
    'EffectGenerator_UsageEffectList',
    'ItemAdvancement_RunicToCreate', 'ItemAdvancement_RunicLootListOverride',
)


def usage_effect_ids(properties):
    ids = []
    for entry in properties.get('EffectGenerator_UsageEffectList') or []:
        value = entry.get('EffectGenerator_EffectID')
        if value:
            ids.append(int(value))
    return ids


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
            if len(parts) >= 2 and int(parts[1]) in CONTAINER_CLASSES:
                ids.append(parts[0].upper())
    ids.sort()
    records, errors = read_records(args.client, args.languages.split(','), ids)
    if errors:
        raise SystemExit('DAT read failed: %s' % errors[0])
    items = {ident: row for ident, row in records.items()
             if any(name in (row.get('properties') or {}) for name in CONTAINER_PROPERTIES)}
    effect_ids = sorted({effect for row in items.values()
                         for effect in usage_effect_ids(row.get('properties') or {})})
    effects, effect_errors = read_records(args.client, args.languages.split(','),
                                          ['%08X' % value for value in effect_ids])
    if effect_errors:
        raise SystemExit('DAT read failed: %s' % effect_errors[0])
    result = {'schema': 1, 'kind': 'containers-raw', 'count': len(items),
              'items': items, 'effects': effects}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('containers: %d items, %d effects -> %s'
          % (len(items), len(effects), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
