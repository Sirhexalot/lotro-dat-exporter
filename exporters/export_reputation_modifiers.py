"""Reputation account modifiers: the client's standing bonuses per faction.

A modifier record (class 5739) carries `AccountModifier_Name`,
`AccountModifier_Description`, `AccountModifier_IsVIPExclusive` and
`Reputation_AccountModifier_ModifierList`: one entry per reputation tier with
`Reputation_AccountModifier_Tier` and `Reputation_AccountModifier_FloatMod`.
A faction (class 1889) points at its modifier with `Reputation_AccountModifier`.
The inventory holds 69 modifier records and 114 factions.

The property name says "account"; it does not say "shared reputation". The
records describe a VIP-exclusive standing bonus that steps with the reputation
tier, so the export keeps the client's own numbers and the catalogue stage
never calls it account-wide.

    python3 exporters/export_reputation_modifiers.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/inventory-2026-12-09.tsv \
        --output ../lotro-data/reputation-modifiers-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

MODIFIER_CLASS = 5739
FACTION_CLASS = 1889


def inventory_ids(inventory):
    found = {FACTION_CLASS: [], MODIFIER_CLASS: []}
    with Path(inventory).open(encoding='utf-8') as handle:
        for line in handle:
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit() and int(parts[1]) in found:
                found[int(parts[1])].append(parts[0].upper())
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()

    ids = inventory_ids(args.inventory)
    if not ids[MODIFIER_CLASS] or not ids[FACTION_CLASS]:
        raise SystemExit('inventory lacks class %d or %d records'
                         % (MODIFIER_CLASS, FACTION_CLASS))
    records, errors = read_records(args.client, args.languages.split(','),
                                   sorted(ids[MODIFIER_CLASS] + ids[FACTION_CLASS]))
    if errors:
        raise SystemExit('DAT read failed for reputation records: %s' % errors[0])
    modifiers = {ident: row for ident, row in records.items()
                 if row.get('class_index') == MODIFIER_CLASS}
    factions = {ident: row for ident, row in records.items()
                if row.get('class_index') == FACTION_CLASS}
    links = {}
    for ident, row in factions.items():
        value = (row.get('properties') or {}).get('Reputation_AccountModifier')
        if isinstance(value, int) and value:
            linked = '%08X' % value
            if linked in modifiers:
                links[ident] = linked
            else:
                raise SystemExit('faction %s points at unknown modifier %s' % (ident, linked))

    result = {'schema': 1, 'kind': 'reputation-modifiers-raw',
              'count': len(modifiers), 'modifiers': modifiers,
              'factions': {'%08X' % int(ident, 16): row for ident, row in factions.items()},
              'links': links,
              'counts': {'modifiers': len(modifiers), 'factions': len(factions),
                         'linked_factions': len(links)}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('reputation modifiers: %d records, %d factions, %d linked -> %s'
          % (len(modifiers), len(factions), len(links), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
