"""The NPC directory: names, services, quests and every placement.

The client record supplies the name, occupation title, greeting, gender, the
quests an NPC hands out or takes part in, and its service flags. The placements
come from `positions.jsonl`, the area ID from `landblock-areas.json`, and the
class name for a trainer from `classes.json`.

Quest bestowers that are not NPCs (bulletin boards, creatures, objects) are
kept as name-only entries with their client class, so every `gives` edge still
resolves to a name.

    python3 -m llb.catalogue.npcs \\
        --source ../lotro-data/npcs-raw.json \\
        --positions ../lotro-data/did-positions-2026-12-08/positions.jsonl \\
        --landblocks ../lotro-data/landblock-areas.json \\
        --givers ../lotro-data/quest-giver-names.json \\
        --classes ../lotro-data/classes.json \\
        --output ../lotro-data/npcs.json
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import re
from pathlib import Path

from .. import __version__
from .names import clean_name

LANGUAGES = ('de', 'en', 'fr')
NPC_CLASS = 1724
BESTOW = re.compile(r'^bestow', re.I)
PART_OF = re.compile(r'^(npctalk|npccomment|npcitemcollection|detect)', re.I)
ROLE_ORDER = ('quest_giver', 'vendor', 'barterer', 'stable_master', 'vault',
              'shared_storage', 'wardrobe', 'trainer')


def localized(value):
    """A client text in all three languages, without export markup.

    The NPC records carry `{value, texts}`; the quest-giver export already
    reduced its names to `{de, en, fr}`.
    """
    if not isinstance(value, dict):
        return None
    if isinstance(value.get('texts'), dict) or 'value' in value:
        texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
        default = value.get('value')
    else:
        texts = value
        default = value.get('en')
    result = {lang: clean_name(texts.get(lang) or default or '', lang) or None
              for lang in LANGUAGES}
    return result if any(result.values()) else None


def class_codes(path):
    """Trainer class code -> localized class name, from the class catalogue."""
    if not path or not Path(path).is_file():
        return {}
    payload = json.loads(Path(path).read_text(encoding='utf-8'))
    return {entry['code']: entry['name'] for entry in payload['classes']
            if entry.get('code') is not None}


def positions_by_did(positions_path, blocks):
    found = defaultdict(list)
    with Path(positions_path).open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            did = row.pop('did')
            area = blocks.get(str(row['region']), {}).get(
                '%d,%d' % (row['block_x'], row['block_y']))
            if area:
                row['area_id'] = area
            found[did].append(row)
    return found


def entry_of(record, places, trainers):
    entry = {}
    name = localized(record.get('name'))
    if name:
        entry['name'] = name
    title = localized(record.get('title'))
    if title:
        entry['title'] = title
    greeting = localized(record.get('greeting'))
    if greeting:
        entry['greeting'] = greeting
    if record.get('gender'):
        entry['gender'] = record['gender']

    gives, part_of = set(), set()
    for row in record.get('active_quests') or []:
        role = str(row.get('role') or '')
        if BESTOW.match(role):
            gives.add(int(row['quest']))
        elif PART_OF.match(role):
            part_of.add(int(row['quest']))
    # A quest can appear with several roles; giving it wins.
    part_of -= gives

    roles = set()
    if gives:
        roles.add('quest_giver')
    if record.get('vendor_items'):
        roles.add('vendor')
    if record.get('barter'):
        roles.add('barterer')
    if record.get('stable_master'):
        roles.add('stable_master')
    if record.get('banker'):
        roles.add('vault')
    if record.get('account_banker'):
        roles.add('shared_storage')
    if record.get('wardrobe'):
        roles.add('wardrobe')
    code = record.get('trainer_class')
    if code:
        roles.add('trainer')
        entry['trainer'] = {'code': code, 'name': trainers.get(code)}
    if roles:
        entry['roles'] = [role for role in ROLE_ORDER if role in roles]
    if gives:
        entry['gives'] = sorted(gives)
    if part_of:
        entry['part_of'] = sorted(part_of)
    if places:
        entry['positions'] = places
    return entry


def build(source, positions_path, landblocks_path, output, givers_path=None,
          classes_path=None):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))['npcs']
    blocks = json.loads(Path(landblocks_path).read_text(encoding='utf-8'))['regions']
    places = positions_by_did(positions_path, blocks)
    trainers = class_codes(classes_path)

    npcs = {}
    for ident, record in sorted(raw.items()):
        npcs[ident] = entry_of(record, places.pop(ident, []), trainers)
    npc_count = len(npcs)

    # Bestowers the NPC class does not cover: keep their names, so a quest's
    # giver edge always has a target entry. A bestower that is an NPC but whose
    # directory record states no give role still keeps the role.
    bestowers = 0
    if givers_path and Path(givers_path).is_file():
        givers = json.loads(Path(givers_path).read_text(encoding='utf-8')).get('givers') or {}
        for ident, record in sorted(givers.items()):
            if ident in npcs:
                roles = npcs[ident].setdefault('roles', [])
                if 'quest_giver' not in roles:
                    roles.append('quest_giver')
                continue
            entry = {'name': localized(record.get('name')),
                     'roles': ['quest_giver']}
            if not entry['name']:
                continue
            title = localized(record.get('title'))
            if title:
                entry['title'] = title
            if record.get('gender'):
                entry['gender'] = record['gender']
            if record.get('class'):
                entry['class'] = record['class']
            entry['bestower'] = True
            remaining = places.pop(ident, [])
            if remaining:
                entry['positions'] = remaining
            npcs[ident] = entry
            bestowers += 1

    for entry in npcs.values():
        if 'roles' in entry:
            entry['roles'] = [role for role in ROLE_ORDER if role in entry['roles']]

    entries = list(npcs.values())
    role_counts = Counter(role for entry in entries for role in entry.get('roles') or [])
    points = [point for entry in entries for point in entry.get('positions') or []]
    payload = {
        'schema': 1, 'generator_version': __version__, 'kind': 'npcs',
        'count': len(npcs),
        'counts': {
            'npcs': npc_count,
            'bestowers_not_npc': bestowers,
            'placed': sum(1 for entry in entries if entry.get('positions')),
            'positions': len(points),
            'layered_positions': sum(1 for point in points if point['layer']),
            'with_area': sum(1 for point in points if point.get('area_id')),
            'quest_givers': role_counts['quest_giver'],
            'vendors': role_counts['vendor'],
            'barterers': role_counts['barterer'],
            'stable_masters': role_counts['stable_master'],
            'vaults': role_counts['vault'],
            'shared_storage': role_counts['shared_storage'],
            'wardrobe': role_counts['wardrobe'],
            'trainers': role_counts['trainer'],
        },
        'npcs': npcs,
    }
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(output)
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--source', type=Path, default=data / 'npcs-raw.json')
    parser.add_argument('--positions', type=Path,
                        default=data / 'did-positions-2026-12-08/positions.jsonl')
    parser.add_argument('--landblocks', type=Path, default=data / 'landblock-areas.json')
    parser.add_argument('--givers', type=Path, default=data / 'quest-giver-names.json')
    parser.add_argument('--classes', type=Path, default=data / 'classes.json')
    parser.add_argument('--output', type=Path, default=data / 'npcs.json')
    args = parser.parse_args()
    result = build(args.source, args.positions, args.landblocks, args.output,
                   args.givers, args.classes)
    counts = result['counts']
    print('npcs: %d (%d placed, %d positions in %d content layers; %d quest givers, '
          '%d vendors, %d stable-masters, %d trainers, %d bestowers not NPC) -> %s'
          % (counts['npcs'], counts['placed'], counts['positions'],
             counts['layered_positions'], counts['quest_givers'], counts['vendors'],
             counts['stable_masters'], counts['trainers'], counts['bestowers_not_npc'],
             args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
