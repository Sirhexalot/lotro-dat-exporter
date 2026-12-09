"""Baubles: the client's bauble directory and one record per bauble skill.

Record `7006CB0A` is the bauble directory. It carries a single property,
`Bauble_SkillList`, naming the skill of every bauble in the Collections panel:
98 entries on the 08.12.2026 client. Falcon's Red Book cites `7006CBA0` for the
same list; in this client that record is a mob ("Gorthorog Berserker"), the
directory sits at `7006CB0A`.

Every listed id is a class-827 skill record — the same class the mounts use,
but the client files them under skill category 166 ("Standard Baubles"). Two
further category-166 skills exist ("Foe-shot Fireworks", "Blue Fireworks") and
are **not** in the directory; they are placeholders and stay out. The relevant
properties are `Skill_Name`, `Skill_Desc`, `Collection_Piece_SourceDesc`,
`Collection_Hide_Entry`, `Collection_Webstore_Item` and `Skill_Icon`. Unlike
mounts, a bauble has one record: no size pair, no
`Skill_MountRacialConversionAnalog`.

All properties are kept; the catalogue stage decides what it publishes.

    python3 exporters/export_baubles.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --output ../lotro-data/baubles-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

DIRECTORY_ID = '7006CB0A'
SKILL_CLASS = 827


def bauble_ids(client, languages, directory=DIRECTORY_ID):
    """The bauble directory's skill ids, in the client's order."""
    records, errors = read_records(client, languages, [directory])
    if errors:
        raise SystemExit('DAT read failed for the bauble directory: %s' % errors[0])
    properties = (records[directory].get('properties') or {})
    ids = properties.get('Bauble_SkillList') or []
    if not ids:
        raise SystemExit('%s carries no Bauble_SkillList' % directory)
    return [int(value) for value in ids]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    parser.add_argument('--directory', default=DIRECTORY_ID,
                        help='record id of the bauble directory (default %s)' % DIRECTORY_ID)
    args = parser.parse_args()
    languages = args.languages.split(',')
    directory = args.directory.upper()

    ids = bauble_ids(args.client, languages, directory)
    records, errors = read_records(args.client, languages,
                                   ['%08X' % ident for ident in ids])
    if errors:
        raise SystemExit('DAT read failed for bauble skills: %s' % errors[0])
    for row in records.values():
        if row.get('class_index') != SKILL_CLASS:
            raise SystemExit('bauble %s is class %s, not %s'
                             % (row.get('id'), row.get('class_index'), SKILL_CLASS))

    result = {'schema': 1, 'kind': 'baubles-raw', 'count': len(records),
              'directory': {'id': directory, 'entries': len(ids)},
              'baubles': records}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('baubles: %d entries, %d skills -> %s' % (len(ids), len(records), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
