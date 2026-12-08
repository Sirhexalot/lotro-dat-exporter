"""Class and race requirements of deeds, from the client's own tables.

A class deed does not carry the requirement on its own record. The client keeps
two directories instead:

- `0x7900020E` lists the advanced class records; each names its class code
  (`AdvTable_Class`) and an accomplishment directory, whose
  `Accomplishment_List` holds the deed ids of that class.
- `0x7900020F` does the same for the races (`RaceTable_Race`).

    python3 exporters/export_deed_requirements.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --output ../lotro-data/deed-requirements.json
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
import sys
from pathlib import Path

from llb.dat.archive import DatArchive
from llb.dat.backend import source_for
from llb.dat.properties import DBPROPERTIES_OFFSET

CLASS_TABLE = 0x7900020E
RACE_TABLE = 0x7900020F


def flatten(value) -> list[int]:
    """The ids of an accomplishment list, however deep the arrays nest."""
    found = []
    for entry in value if isinstance(value, (list, tuple)) else []:
        if isinstance(entry, int):
            found.append(entry)
        else:
            found.extend(flatten(entry))
    return found


def read_table(archive: DatArchive, decoder, table: int, list_name: str,
               code_name: str, directory_name: str) -> dict[int, int]:
    """Deed id -> class or race code, from one of the client's directories."""
    data = archive.read(table)
    if data is None:
        return {}
    props = decoder.decode(data)
    classes = {}
    for ident in props.get(list_name).value or []:
        record = archive.read(ident + DBPROPERTIES_OFFSET)
        if record is None:
            continue
        fields = decoder.decode(record)
        code = fields.get(code_name)
        directory = fields.get(directory_name)
        if code is None or directory is None:
            continue
        directory_record = archive.read(directory.value + DBPROPERTIES_OFFSET)
        if directory_record is None:
            continue
        directory_fields = decoder.decode(directory_record)
        listing = directory_fields.get('Accomplishment_List')
        for deed in flatten(listing.value if listing is not None else []):
            classes.setdefault(deed, code.value)
    return classes


def build(client: Path) -> dict:
    source = source_for(client, ['en'])
    archive = DatArchive(client / 'client_gamelogic.dat').open()
    classes = read_table(archive, source.decoder, CLASS_TABLE,
                         'AdvTable_LevelTableList', 'AdvTable_Class',
                         'AdvTable_AccomplishmentDirectory')
    races = read_table(archive, source.decoder, RACE_TABLE,
                       'RaceTable_RaceTableList', 'RaceTable_Race',
                       'RaceTable_AccomplishmentDirectory')
    archive.close()
    deeds = {}
    for deed in set(classes) | set(races):
        entry = {}
        if deed in classes:
            entry['class'] = classes[deed]
        if deed in races:
            entry['race'] = races[deed]
        deeds['%08X' % (deed & 0xffffffff)] = entry
    return {
        'schema': 1,
        'kind': 'deed-requirements',
        'count': len(deeds),
        'deeds': dict(sorted(deeds.items())),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    root = Path.home() / 'Developer' / 'Lotro' / 'lotro-data'
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--output', type=Path,
                        default=root / 'deed-requirements.json')
    args = parser.parse_args()
    result = build(args.client)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('deed requirements: %d deeds -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
