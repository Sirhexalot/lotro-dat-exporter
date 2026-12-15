"""Mobs: the client's creature records with their classification and loot.

Every record of the client's mob class (1723 in the inventory, 20,835 records)
carries a name, the agent classification (alignment, class, filter, genus as a
flag mask, species, sub-species), the monster division and optional loot lists.
This is the data behind Companion's `mobs.xml` and its mob labels.

    python3 exporters/export_mobs.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ../lotro-data/mobs-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

MOB_CLASS = 1723
FIELDS = ('Name', 'Agent_Alignment', 'Agent_Class', 'Agent_ClassificationFilter',
          'Agent_Genus', 'Agent_Species', 'Agent_ShowSubspecies',
          'Agent_Subspecies', 'Quest_MonsterDivision',
          'LootGen_BarterTrophyList', 'LootGen_ReputationTrophyList',
          'LootGen_TreasureList_Override', 'LootGen_TrophyList_Override',
          'LootGen_GeneratesTrophies', 'Loot_IsRemoteLootable',
          'Reputation_PositiveFaction')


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
            if len(parts) >= 2 and int(parts[1]) == MOB_CLASS:
                ids.append(parts[0].upper())
    ids.sort()
    if not ids:
        raise SystemExit('no mob records in %s' % args.inventory)
    records, errors = read_records(args.client, args.languages.split(','), ids)
    if errors:
        raise SystemExit('DAT read failed: %s' % errors[0])
    mobs = {}
    for ident, row in records.items():
        properties = row.get('properties') or {}
        mobs[ident] = {name: properties[name] for name in FIELDS
                       if name in properties}
    result = {'schema': 1, 'kind': 'mobs-raw', 'count': len(mobs),
              'mobs': mobs}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('mobs: %d -> %s' % (len(mobs), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
