"""Hobbies: the client's hobby records, their find profiles and the region records.

A hobby record (class 2131) names its titles, its items and one find profile
per territory. The profile (class 2153) lists the items that can turn up there
with a proficiency window (`HobbyRewardProfile_MinProficiency`,
`HobbyRewardProfile_MaxProficiency`) and a selection weight. The territory is
an area record (class 692) with its localized `Area_Name` — the same name the
catalogue's area tree carries ("Croftlands", "Entwash").

The two hobbies are exactly the class-2131 records of the client inventory, so
this exporter needs no directory record and no id list. For birding the items
are the bird records (class 796) with `Hobby_Birding_BirdType`,
`Hobby_Birding_ElvishName` and their icon ids.

All properties are kept: this stage is the faithful read, the catalogue stage
decides what it publishes.

    python3 exporters/export_hobbies.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/inventory-2026-12-09.tsv \
        --output ../lotro-data/hobbies-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

HOBBY_CLASS = 2131
PROFILE_CLASS = 2153
TERRITORY_CLASS = 692
TITLE_CLASS = 1470
ITEM_CLASSES = {795, 796, 797, 798, 799, 800, 801, 802, 803, 804, 805, 2814}


def class_ids(inventory, wanted):
    """Inventory ids per class, for the classes this export needs."""
    found = {value: [] for value in wanted}
    with Path(inventory).open(encoding='utf-8') as handle:
        for line in handle:
            parts = line.split()
            if len(parts) < 2:
                continue
            try:
                value = int(parts[1])
            except ValueError:
                continue
            if value in found:
                found[value].append(parts[0].upper())
    return found


def read(client, languages, ids, what):
    if not ids:
        return {}
    records, errors = read_records(client, languages, ids)
    if errors:
        raise SystemExit('DAT read failed for %s: %s' % (what, errors[0]))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()
    languages = args.languages.split(',')

    inventory = class_ids(args.inventory, {HOBBY_CLASS})
    hobby_ids = sorted(inventory[HOBBY_CLASS])
    if not hobby_ids:
        raise SystemExit('no class-%d hobby records in %s' % (HOBBY_CLASS, args.inventory))
    hobbies = read(args.client, languages, hobby_ids, 'hobbies')

    profiles, territories, titles, items = set(), set(), set(), set()
    for row in hobbies.values():
        if row.get('class_index') != HOBBY_CLASS:
            raise SystemExit('hobby %s is class %s' % (row.get('id'), row.get('class_index')))
        properties = row.get('properties') or {}
        for entry in properties.get('Hobby_TreasureProfileList') or []:
            if isinstance(entry, dict) and entry.get('Hobby_TreasureProfile'):
                profiles.add('%08X' % entry['Hobby_TreasureProfile'])
            if isinstance(entry, dict) and entry.get('Hobby_Territory'):
                territories.add('%08X' % entry['Hobby_Territory'])
        for value in properties.get('Hobby_TitleList') or []:
            if isinstance(value, dict) and value.get('Hobby_Title'):
                titles.add('%08X' % value['Hobby_Title'])
            elif isinstance(value, int) and value:
                titles.add('%08X' % value)
        for value in properties.get('Hobby_ItemList') or []:
            if isinstance(value, int) and value:
                items.add('%08X' % value)

    profile_rows = read(args.client, languages, sorted(profiles), 'hobby profiles')
    for row in profile_rows.values():
        if row.get('class_index') != PROFILE_CLASS:
            raise SystemExit('profile %s is class %s, not %d'
                             % (row.get('id'), row.get('class_index'), PROFILE_CLASS))
        for entry in (row.get('properties') or {}).get('HobbyRewardProfile_ItemArray') or []:
            if isinstance(entry, dict) and entry.get('HobbyRewardProfile_Item'):
                items.add('%08X' % entry['HobbyRewardProfile_Item'])

    territory_rows = read(args.client, languages, sorted(territories), 'hobby territories')
    for row in territory_rows.values():
        if row.get('class_index') != TERRITORY_CLASS:
            raise SystemExit('territory %s is class %s, not %d'
                             % (row.get('id'), row.get('class_index'), TERRITORY_CLASS))

    title_rows = read(args.client, languages, sorted(titles), 'hobby titles')
    item_rows = read(args.client, languages, sorted(items), 'hobby items')
    wrong = sorted(row.get('id') for row in item_rows.values()
                   if row.get('class_index') not in ITEM_CLASSES)
    if wrong:
        raise SystemExit('hobby items of an unexpected class: %s' % ', '.join(wrong[:5]))
    bird_types = sorted({(row.get('properties') or {}).get('Hobby_Birding_BirdType')
                         for row in item_rows.values()
                         if (row.get('properties') or {}).get('Hobby_Birding_BirdType')})

    result = {
        'schema': 1,
        'kind': 'hobbies-raw',
        'count': len(hobbies),
        'hobbies': hobbies,
        'profiles': profile_rows,
        'territories': territory_rows,
        'titles': title_rows,
        'items': item_rows,
        'counts': {'hobbies': len(hobbies), 'profiles': len(profile_rows),
                   'territories': len(territory_rows), 'titles': len(title_rows),
                   'items': len(item_rows), 'bird_types': len(bird_types)},
        'bird_types': bird_types,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('hobbies: %d (%s), %d profiles, %d territories, %d titles, %d items, %d bird types -> %s'
          % (len(hobbies), ', '.join(sorted(row['id'] for row in hobbies.values())),
             len(profile_rows), len(territory_rows), len(title_rows), len(item_rows),
             len(bird_types), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
