"""Stage 1 for class definitions: the class directory and its records.

The directory is properties at 0x7900020E (read as 7000020E, the reader adds
the properties offset); `AdvTable_LevelTableList` holds the 12 class ids.

    python3 exporters/export_classes.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --libraries "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib" \
        --output ../lotro-data/classes-raw.json
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
import tempfile
from pathlib import Path

from lotro_dat_exporter.dat.backend import read_records

HERE = Path(__file__).resolve().parents[1]  # repository root
DIRECTORY_ID = '7000020E'


def dump(ids, client, libraries, languages, work, name):
    """Read the given ids from the client."""
    records, errors = read_records(client, languages.split(','), ids)
    if errors:
        raise SystemExit('DAT read failed: %s' % errors[0])
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, default=None,
                        help='Unused; the reader is Python now')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='lotro-classes-') as folder:
        work = Path(folder)
        directory = dump([DIRECTORY_ID], args.client, args.libraries,
                         args.languages, work, 'directory')[DIRECTORY_ID]
        ids = ['%08X' % int(value)
               for value in directory['properties']['AdvTable_LevelTableList']]
        classes = dump(ids, args.client, args.libraries, args.languages, work, 'classes')
    result = {'schema': 1, 'kind': 'classes-raw', 'directory': directory,
              'classes': classes, 'count': len(classes)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    temp.replace(args.output)
    print('classes: %d -> %s' % (len(classes), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
