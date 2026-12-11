"""Allegiances: the client's seven allegiance records.

A record (class 4106) names the allegiance, its description, its group code,
the minimum level to pledge, thirty deeds, its travel skill and its tab icons.
The client's inventory holds exactly seven class-4106 records, so this export
needs no directory record and no id list.

All properties are kept; the catalogue stage resolves the group label and the
names of the deeds and the travel skill from the same build.

    python3 exporters/export_allegiances.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/inventory-2026-12-09.tsv \
        --output ../lotro-data/allegiances-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

ALLEGIANCE_CLASS = 4106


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
            if len(parts) >= 2 and parts[1].isdigit() and int(parts[1]) == ALLEGIANCE_CLASS:
                ids.append(parts[0].upper())
    if not ids:
        raise SystemExit('no class-%d allegiance records in %s'
                         % (ALLEGIANCE_CLASS, args.inventory))

    records, errors = read_records(args.client, args.languages.split(','), sorted(ids))
    if errors:
        raise SystemExit('DAT read failed for allegiance records: %s' % errors[0])
    deeds, skills = set(), set()
    for row in records.values():
        if row.get('class_index') != ALLEGIANCE_CLASS:
            raise SystemExit('%s is class %s, not %d'
                             % (row.get('id'), row.get('class_index'), ALLEGIANCE_CLASS))
        properties = row.get('properties') or {}
        deeds.update(value for value in properties.get('Allegiance_DeedList') or []
                     if isinstance(value, int) and value)
        skill = properties.get('Allegiance_TravelSkill')
        if isinstance(skill, int) and skill:
            skills.add(skill)

    result = {'schema': 1, 'kind': 'allegiances-raw', 'count': len(records),
              'allegiances': records,
              'counts': {'allegiances': len(records), 'deeds': len(deeds),
                         'travel_skills': len(skills)}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('allegiances: %d records, %d deed ids, %d travel skills -> %s'
          % (len(records), len(deeds), len(skills), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
