"""Collections: the client's collection directory and one record per set.

Record `700400A9` is the collection directory (class 3994). It carries a single
property, `CollectionControl_CollectionList`, naming every set in the game's
Collections panel: 29 entries on the 08.12.2026 client. A set bundles mounts
or pets; collecting every piece earns the set's title.

Every listed id is a class-3996 record with `Collection_Name`,
`Collection_Category` (1 = mounts, 2 = pets), `Collection_DID_PieceList` (the
pieces, each a mount or pet skill named by `Skill_Name`),
`Collection_TreasureDID` (the reward; a class-1406 QuestTreasure whose
`QuestTreasure_FixedTitleArray` names title records) and `Usage_RequiredRaces`
(race codes: 81 hobbit and 73 dwarf are the small riders, 23 man, 65 elf, 114
beorning and 117 high-elf the tall ones). Twenty-two sets are for mounts, seven
for pets; eleven sets exist once per rider size.

All properties are kept; the catalogue stage decides what it publishes.

    python3 exporters/export_collections.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --output ../lotro-data/collections-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

DIRECTORY_ID = '700400A9'
SET_CLASS = 3996
TREASURE_CLASS = 1406


def collection_ids(client, languages, directory=DIRECTORY_ID):
    """The collection directory's set ids, in the client's order."""
    records, errors = read_records(client, languages, [directory])
    if errors:
        raise SystemExit('DAT read failed for the collection directory: %s' % errors[0])
    properties = (records[directory].get('properties') or {})
    ids = properties.get('CollectionControl_CollectionList') or []
    if not ids:
        raise SystemExit('%s carries no CollectionControl_CollectionList' % directory)
    return [int(value) for value in ids]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    parser.add_argument('--directory', default=DIRECTORY_ID,
                        help='record id of the collection directory (default %s)' % DIRECTORY_ID)
    args = parser.parse_args()
    languages = args.languages.split(',')
    directory = args.directory.upper()

    ids = collection_ids(args.client, languages, directory)
    wanted = ['%08X' % ident for ident in ids]
    # The reward records ride along: a set's treasure names its title.
    treasures = []
    sets, errors = read_records(args.client, languages, wanted)
    if errors:
        raise SystemExit('DAT read failed for collections: %s' % errors[0])
    for row in sets.values():
        if row.get('class_index') != SET_CLASS:
            raise SystemExit('collection %s is class %s, not %s'
                             % (row.get('id'), row.get('class_index'), SET_CLASS))
        treasure = row['properties'].get('Collection_TreasureDID')
        if isinstance(treasure, int):
            treasures.append('%08X' % treasure)
    treasure_records, errors = read_records(args.client, languages, sorted(set(treasures)))
    if errors:
        raise SystemExit('DAT read failed for collection treasures: %s' % errors[0])
    for row in treasure_records.values():
        if row.get('class_index') != TREASURE_CLASS:
            raise SystemExit('treasure %s is class %s, not %s'
                             % (row.get('id'), row.get('class_index'), TREASURE_CLASS))

    result = {'schema': 1, 'kind': 'collections-raw', 'count': len(sets),
              'directory': {'id': directory, 'entries': len(ids)},
              'collections': sets, 'treasures': treasure_records}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('collections: %d sets, %d treasures -> %s'
          % (len(sets), len(treasure_records), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
