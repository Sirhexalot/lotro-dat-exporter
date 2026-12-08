"""Mounts: the client's mount directory and one record per mount skill.

Record `70048B29` is the mount directory. It carries a single property,
`Mount_SkillList`, naming the skill of every mount. A mount that exists for
both rider sizes has two entries, one per size; the pairs are linked through
`Skill_MountRacialConversionAnalog` in both directions (669 of 669 entries on
the 08.12.2026 client).

Every listed id is a class-827 skill record. The mount-relevant properties are
`Skill_Name`, `Skill_Desc`, `Collection_Piece_SourceDesc` (where the mount comes
from), `Collection_Hide_Entry` (left out of the Mounts collection),
`Collection_Webstore_Item` (sold in the store), `Collection_Piece_DisplayEntDID`
(the model), `Collection_Piece_CustomCamera` and `Skill_Icon`. The war-steed
skills carry the `Skill_Warsteed…` conversion properties and have no collection
fields at all.

All properties are kept: this stage is the faithful read, and the catalogue
stage decides what it publishes.

    python3 exporters/export_mounts.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --output ../lotro-data/mounts-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

DIRECTORY_ID = '70048B29'
SKILL_CLASS = 827


def mount_ids(client, languages, directory=DIRECTORY_ID):
    """The mount directory's skill ids, in the client's order."""
    records, errors = read_records(client, languages, [directory])
    if errors:
        raise SystemExit('DAT read failed for the mount directory: %s' % errors[0])
    properties = (records[directory].get('properties') or {})
    ids = properties.get('Mount_SkillList') or []
    if not ids:
        raise SystemExit('%s carries no Mount_SkillList' % directory)
    return [int(value) for value in ids]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    parser.add_argument('--directory', default=DIRECTORY_ID,
                        help='record id of the mount directory (default %s)' % DIRECTORY_ID)
    args = parser.parse_args()
    languages = args.languages.split(',')
    directory = args.directory.upper()

    ids = mount_ids(args.client, languages, directory)
    records, errors = read_records(args.client, languages,
                                   ['%08X' % ident for ident in ids])
    if errors:
        raise SystemExit('DAT read failed for mount skills: %s' % errors[0])
    skills = 0
    warsteeds = 0
    for row in records.values():
        if row.get('class_index') != SKILL_CLASS:
            raise SystemExit('mount %s is class %s, not %s'
                             % (row.get('id'), row.get('class_index'), SKILL_CLASS))
        skills += 1
        if any(name.startswith('Skill_Warsteed') for name in row['properties']):
            warsteeds += 1

    result = {'schema': 1, 'kind': 'mounts-raw', 'count': skills,
              'directory': {'id': directory, 'entries': len(ids)},
              'warsteeds': warsteeds,
              'mounts': records}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('mounts: %d entries, %d skills (%d war-steeds) -> %s'
          % (len(ids), skills, warsteeds, args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
