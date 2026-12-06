"""Stage 1 for item sets: the set directory and every set record from the DAT.

The directory record is properties at 0x79009869 (the record id itself, passed
as 0x70009869 because DatSourceReader adds the properties offset); the set
definitions are class 1824 records.

    python3 exporters/export_item_sets.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --libraries "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib" \
        --output ../lotro-data/sets-raw.jsonl
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
import tempfile
from pathlib import Path

from lotro_dat_exporter.dat.backend import read_records

HERE = Path(__file__).resolve().parents[1]  # repository root
DIRECTORY_ID = '70009869'
SET_CLASS = 1824


def dump(ids, client, libraries, languages, work, name):
    """The given ids as records, in id order."""
    records, errors = read_records(client, languages.split(','), ids)
    if errors:
        raise SystemExit('DAT read failed: %s' % errors[0])
    return list(records.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, default=None,
                        help='Unused; the reader is Python now')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='lotro-sets-') as folder:
        work = Path(folder)
        directory = dump([DIRECTORY_ID], args.client, args.libraries, args.languages, work, 'dir')[0]
        ids = ['%08X' % int(value)
               for value in directory['properties']['Set_Directory_GameSetList']]
        records = dump(ids, args.client, args.libraries, args.languages, work, 'sets')
    sets = {row['id']: row for row in records if row.get('class_index') == SET_CLASS}
    result = {
        'schema': 1,
        'kind': 'item-sets-raw',
        'directory': directory,
        'sets': sets,
        'counts': {'directory': len(ids), 'records': len(records), 'sets': len(sets)},
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    temp.replace(args.output)
    print(json.dumps(result['counts'], ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
