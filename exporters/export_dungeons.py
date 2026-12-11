"""Dungeons: every class-691 interior area record of the client.

A dungeon record carries `Dungeon_Name`, `Dungeon_ParentDungeon`,
`Dungeon_MapData`/`Dungeon_MiniMapData`, `Dungeon_Allowed_Mount_Types`,
`Dungeon_Music` and the area flags `Area_AggroPing_MinLevelAllowed`,
`Area_AllowSummoning` and `Area_Allow_Outfits`. The inventory holds 1,325
records: the client's interiors, not our instance-finder selection.

All properties are kept; the catalogue stage decides what it publishes.

    python3 exporters/export_dungeons.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/inventory-2026-12-09.tsv \
        --output ../lotro-data/dungeons-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

DUNGEON_CLASS = 691


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()

    ids = []
    with Path(args.inventory).open(encoding='utf-8') as handle:
        for line in handle:
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit() and int(parts[1]) == DUNGEON_CLASS:
                ids.append(parts[0].upper())
    if not ids:
        raise SystemExit('no class-%d dungeon records in %s' % (DUNGEON_CLASS, args.inventory))

    records, errors = read_records(args.client, args.languages.split(','), sorted(ids))
    if errors:
        raise SystemExit('DAT read failed for dungeons: %s' % errors[0])
    wrong = sorted(ident for ident, row in records.items()
                   if row.get('class_index') != DUNGEON_CLASS)
    if wrong:
        raise SystemExit('records of another class: %s' % ', '.join(wrong[:5]))
    with_name = sum(1 for row in records.values()
                    if (row.get('properties') or {}).get('Dungeon_Name'))
    result = {'schema': 1, 'kind': 'dungeons-raw', 'count': len(records),
              'named': with_name, 'dungeons': records}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('dungeons: %d records (%d named) -> %s' % (len(records), with_name, args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
