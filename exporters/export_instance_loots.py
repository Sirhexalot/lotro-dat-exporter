"""Instance loot: the skirmish/instance lookup tables of the client.

A chest points at one of the custom skirmish loot tables
(`LootGen_CustomSkirmishLootLookupTable`, kept as `customSkirmishLootTableId`
in `containers.json`). A table lists lookup entries; an entry names the
encounter, the match parameters (difficulty tier, group size, level band) and
its trophy list. This is the data behind Companion's `instanceLoots.xml`.

    python3 exporters/export_instance_loots.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ../lotro-data/instance-loots-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from lotro_dat_exporter.dat.backend import read_records

# Client class of the lookup tables (7 records; containers reference 5).
TABLE_CLASS = 2729


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en')
    args = parser.parse_args()
    languages = args.languages.split(',')

    ids = []
    with args.inventory.open(encoding='utf-8') as handle:
        for line in handle:
            parts = line.split()
            if len(parts) >= 2 and int(parts[1]) == TABLE_CLASS:
                ids.append(parts[0].upper())
    ids.sort()
    if not ids:
        raise SystemExit('no lookup tables in %s' % args.inventory)

    tables, errors = read_records(args.client, languages, ids)
    if errors:
        raise SystemExit('DAT read failed: %s' % errors[0])
    entry_ids = []
    for row in tables.values():
        entries = (row.get('properties') or {}).get('SkirmishCustomLootLookupTable_Array') or []
        entry_ids.extend(str(value) for value in entries)
    entries, entry_errors = read_records(
        args.client, languages, ['%08X' % int(value) for value in entry_ids])
    if entry_errors:
        raise SystemExit('DAT read failed: %s' % entry_errors[0])
    parameter_ids = []
    for row in entries.values():
        properties = row.get('properties') or {}
        value = properties.get('SkirmishTreasureLookup_SkirmishMatchParametersDID')
        if value:
            parameter_ids.append(str(value))
    parameters, parameter_errors = read_records(
        args.client, languages, ['%08X' % int(value) for value in parameter_ids])
    if parameter_errors:
        raise SystemExit('DAT read failed: %s' % parameter_errors[0])

    result = {
        'schema': 1,
        'kind': 'instance-loots-raw',
        'count': len(tables),
        'tables': {ident: {'id': ident, 'entries': [
            str(value) for value in (row.get('properties') or {}).get(
                'SkirmishCustomLootLookupTable_Array') or []]}
            for ident, row in tables.items()},
        'entries': entries,
        'parameters': parameters,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    temp.replace(args.output)
    print('instance loot: %d tables, %d entries, %d parameter sets -> %s'
          % (len(tables), len(entries), len(parameters), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
