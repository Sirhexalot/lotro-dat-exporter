#!/usr/bin/env python3
"""Stage 1 for relics: the client's legendary relics, read from class 2219.

Class 2219 (`Runic*`) is the client's relic object. It is not an item: the 706
records carry `Runic_Name`, `Runic_Tier`, `Runic_Level`, `Runic_Type`,
`Runic_ValidContainerSlots`, `Mod_Array` and the usage gates, but not a single
`Item_*` property an inventory item has (no quality, no category, no stack
size, no bind mode). None of the 706 ids appears in `items.json`, and no item
carries the same name. The relic is what a sealed item turns into: 391 item
records name a relic in `ItemAdvancement_RunicToCreate`, and the two loot
classes 2229 (`relicsList`) and 2239 (`relicsTreasureGroup`) name relic ids.

So this is a family of its own. The export keeps every property of every
class-2219 record, because stage 2 resolves the mods through `stats.json`,
`progressions.json` and reads the cross-references from the item and loot
exports. Read-only; writes one JSON file.

    python3 exporters/export_relics.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-12-09/inventory.tsv \
        --output ../lotro-data/relics-raw.json
"""
import argparse
import json
import sys
from pathlib import Path

import _path  # noqa: F401  (repository root on sys.path)
from llb.dat.backend import read_records

RELIC_CLASS = 2219
LANGUAGES = ('de', 'en', 'fr')


def build(rows: list[dict]) -> dict:
    """One row per class-2219 record, with the record's own properties."""
    records = {}
    without_name = 0
    for row in rows:
        if row.get('class_index') != RELIC_CLASS:
            continue
        name = (row.get('properties') or {}).get('Runic_Name') or {}
        texts = name.get('texts') if isinstance(name, dict) else None
        if not any(isinstance((texts or {}).get(language), str)
                   and (texts or {}).get(language).strip()
                   for language in LANGUAGES):
            without_name += 1
        records[row['id']] = row
    return {
        'schema': 1,
        'kind': 'relics',
        'source': 'client DAT class 2219 (Runic)',
        'class_index': RELIC_CLASS,
        'count': len(records),
        'counts': {'class_2219': len(records), 'without_name': without_name},
        'records': records,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True,
                        help='inventory.tsv of the same client export')
    parser.add_argument('--languages', default='de,en,fr')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/relics-raw.json')
    args = parser.parse_args()
    ids = []
    with args.inventory.open(encoding='utf-8') as handle:
        for line in handle:
            fields = line.split()
            if len(fields) >= 2 and int(fields[1]) == RELIC_CLASS:
                ids.append(fields[0].upper())
    if not ids:
        raise SystemExit('No class-2219 records in %s' % args.inventory)
    records, errors = read_records(args.client, tuple(args.languages.split(',')), ids)
    if errors:
        raise SystemExit('DAT read failed: %s' % errors[0])
    result = build(list(records.values()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n',
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    counts = result['counts']
    print('relics: %(class_2219)d (%(without_name)d without a name) -> %(path)s'
          % {**counts, 'path': args.output})
    return 0


if __name__ == '__main__':
    sys.exit(main())
