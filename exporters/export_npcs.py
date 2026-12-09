"""NPC records (class 1724) with the parts a directory page shows.

One record per NPC: the localized name, occupation title and greeting, the
gender from the name tag, the quests the NPC hands out or takes part in, and the
service flags (vendor, stable-master, vault, shared storage, wardrobe, trainer).
The catalogue stage joins these to the placements in `positions.jsonl`.

    python3 exporters/export_npcs.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-12-08/inventory.tsv \
        --output ../lotro-data/npcs-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
import re
from pathlib import Path

from llb.dat.backend import read_records

NPC_CLASS = 1724
GENDER_TAG = re.compile(r'\[([^\]]*)\]')


def gender_of(name):
    """The client marks a gender in the English name (`Carlo Blagrove[mn]`)."""
    match = GENDER_TAG.search(name or '')
    if not match:
        return None
    tag = match.group(1).lower()
    if 'm' in tag:
        return 'MALE'
    if 'f' in tag:
        return 'FEMALE'
    return None


def int_list(value):
    """Vendor lists arrive as a JSON string in some records and as a list in others."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return []
    if not isinstance(value, list):
        return []
    return [int(entry) for entry in value if isinstance(entry, (int, str))
            and str(entry).isdigit()]


def quest_roles(value):
    rows = []
    for entry in value or []:
        if not isinstance(entry, dict):
            continue
        quest = entry.get('QuestDispenser_Quest')
        role = entry.get('QuestDispenser_RoleName')
        if isinstance(quest, int) and quest and role:
            rows.append({'quest': quest, 'role': str(role)})
    return rows


def curated(record):
    """The fields the NPC directory uses, straight from the client record."""
    properties = record.get('properties') or {}
    name = properties.get('Name')
    english = ((name or {}).get('texts') or {}).get('en') or (name or {}).get('value')
    return {
        'id': record['id'],
        'class_index': record.get('class_index'),
        'name': name,
        'title': properties.get('OccupationTitle'),
        'greeting': properties.get('NPC_ActionPicker_GreetingString'),
        'gender': gender_of(english),
        'active_quests': quest_roles(properties.get('QuestDispenser_ActiveQuests')),
        'vendor_items': int_list(properties.get('Vendor_ItemList')),
        'barter': bool(properties.get('Barter_ProfileArray')),
        'trainer_class': properties.get('SkillTrainer_Class') or None,
        'banker': properties.get('NPC_Is_Banker') == 1,
        'account_banker': properties.get('NPC_Is_AccountBanker') == 1,
        'wardrobe': properties.get('NPC_Is_WardrobeBanker') == 1,
        'stable_master': 'Travel_Stablemaster_MustBeDiscovered' in properties,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    parser.add_argument('--ids', default='',
                        help='comma-separated record ids instead of the whole inventory')
    args = parser.parse_args()

    if args.ids:
        ids = sorted({value.strip().upper() for value in args.ids.split(',') if value.strip()})
    else:
        with args.inventory.open(encoding='utf-8') as inventory:
            rows = (line.split() for line in inventory)
            ids = sorted({row[0].upper() for row in rows
                          if len(row) >= 2 and int(row[1]) == NPC_CLASS})
    if not ids:
        raise SystemExit('no class-%d records in %s' % (NPC_CLASS, args.inventory))
    records, errors = read_records(args.client, args.languages.split(','), ids)
    if errors:
        raise SystemExit('DAT read failed for NPCs: %s' % errors[0])

    npcs = {}
    for ident, record in records.items():
        if record.get('class_index') != NPC_CLASS:
            raise SystemExit('%s is class %s, not %d'
                             % (ident, record.get('class_index'), NPC_CLASS))
        npcs[ident] = curated(record)
    payload = {'schema': 1, 'kind': 'npcs-raw', 'count': len(npcs), 'npcs': npcs}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('npcs: %d client records -> %s' % (len(npcs), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
