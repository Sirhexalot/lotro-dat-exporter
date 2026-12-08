"""Factions: the client's reputation factions with their tier thresholds.

Every record of the client's faction class (1889 in the inventory, 114 records)
carries the name, description, tier range and the reputation advancement table.
The table is a WState object graph (class 849), not a property set, and is read
without the properties offset.

    python3 exporters/export_factions.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ../lotro-data/factions-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records
from llb.dat.wstate import CLASS_LIBRARY_ID, decode_wstate, load_classes_registry

FACTION_CLASS = 1889
FIELDS = ('Reputation_Faction_Name', 'Reputation_Faction_Description',
          'Reputation_Faction_AdvancementTable', 'Reputation_Faction_DefaultTier',
          'Reputation_LowestTier', 'Reputation_HighestTier')
# The advancement table's one attribute in class 849.
ADVANCEMENT_ATTRIBUTE = '267720940'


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
            if len(parts) >= 2 and int(parts[1]) == FACTION_CLASS:
                ids.append(parts[0].upper())
    ids.sort()
    if not ids:
        raise SystemExit('no faction records in %s' % args.inventory)
    records, errors = read_records(args.client, args.languages.split(','), ids)
    if errors:
        raise SystemExit('DAT read failed: %s' % errors[0])
    table_ids = sorted({(row.get('properties') or {}).get(
        'Reputation_Faction_AdvancementTable') for row in records.values()} - {None, 0})
    tables = read_advancement_tables(args.client, table_ids)
    factions = {}
    for ident, row in records.items():
        properties = row.get('properties') or {}
        entry = {name: properties[name] for name in FIELDS if name in properties}
        table = properties.get('Reputation_Faction_AdvancementTable')
        if table in tables:
            entry['advancement'] = tables[table]
        factions[ident] = entry
    result = {'schema': 1, 'kind': 'factions-raw', 'count': len(factions),
              'factions': factions}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('factions: %d records, %d advancement tables -> %s'
          % (len(factions), len(tables), args.output))
    return 0


def read_advancement_tables(client, table_ids):
    """Tier -> threshold per table, from the WState graph (no properties offset)."""
    from llb.dat.backend import source_for

    source = source_for(client, ['en']).open()
    try:
        registry = load_classes_registry(source.archive.read(CLASS_LIBRARY_ID))
        tables = {}
        for ident in table_ids:
            data = source.archive.read(ident)
            if data is None:
                continue
            instance = decode_wstate(data, registry).value_for_orphan()
            if instance is None:
                continue
            values = instance.get(ADVANCEMENT_ATTRIBUTE)
            if values:
                tables[int(ident)] = [int(value) for value in values]
        return tables
    finally:
        source.close()


if __name__ == '__main__':
    raise SystemExit(main())
