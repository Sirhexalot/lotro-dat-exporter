"""Stage 2 for tasks: the quest records a task board offers, as their own file.

A task is a quest record like any other; `Quest_Category = 112` is what makes it
a task. The game word is "Task" (English), "Auftrag" (German) and "Tâche"
(French) — not to be confused with an ordinary quest, which the client calls an
"Aufgabe". A task is taken from a task board, hands in a number of trophies and
pays experience and reputation with the region's faction; it has no dialogue,
no chain and no item reward, and most can be repeated without limit.

The records stay in `quests.json`; this file is a view on them, so nothing that
counts, lists or maps quests changes. It carries what a task page shows: name
and description in three languages, the challenge level, the hand-in item with
its number, the faction and reputation tier, the repeat limit and the client's
objective block with the board's own texts.

    python3 -m llb.catalogue.tasks \\
        --export ../lotro-data/full-dat-2026-12-08 \\
        --items ~/.cache/llb-catalogue/items.json \\
        --factions ~/.cache/llb-catalogue/factions.json \\
        --output ~/.cache/llb-catalogue/tasks.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .names import clean_name
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
TASK_CATEGORY = 112


def localized(value):
    """A client text in all three languages, cleaned the way the site shows it."""
    if not isinstance(value, dict):
        return None
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    default = value.get('value')
    result = {}
    for language in LANGUAGES:
        text = clean_name(texts.get(language) or default or '', language)
        result[language] = text or None
    return result if any(result.values()) else None


def located(value):
    """An existing localized name, cleaned again (catches leftover client tags)."""
    if not isinstance(value, dict):
        return None
    result = {language: clean_name(value.get(language) or '', language) or None
              for language in LANGUAGES}
    return result if any(result.values()) else None


def item_events(node, found):
    """Every `QuestEvent_ItemDID` in an objective block, with its number."""
    if isinstance(node, dict):
        ident = node.get('QuestEvent_ItemDID')
        if isinstance(ident, int):
            number = node.get('QuestEvent_Number')
            if not isinstance(number, int):
                number = 0
            found[ident] = max(found.get(ident, 0), number)
        for value in node.values():
            item_events(value, found)
    elif isinstance(node, list):
        for value in node:
            item_events(value, found)


def build(export, items_path, factions_path, output):
    quests = json.loads((Path(export) / 'quests.json').read_text(encoding='utf-8'))
    items = {}
    if items_path and Path(items_path).is_file():
        items = json.loads(Path(items_path).read_text(encoding='utf-8')).get('items') or {}
    factions = {}
    if factions_path and Path(factions_path).is_file():
        raw_factions = (json.loads(Path(factions_path).read_text(encoding='utf-8'))
                        .get('factions') or {})
        entries = raw_factions.values() if isinstance(raw_factions, dict) else raw_factions
        for entry in entries:
            factions[entry.get('id')] = entry

    rows = []
    for record in quests:
        properties = record.get('properties') or {}
        if properties.get('Quest_Category') != TASK_CATEGORY:
            continue
        name = localized(record.get('title')) or localized(properties.get('Quest_Name'))
        if not name:
            continue

        found = {}
        item_events(record.get('objectives') or [], found)
        hand_in = []
        for ident, number in sorted(found.items(), key=lambda pair: (-pair[1], pair[0])):
            entry = {'id': '%08X' % ident, 'count': number}
            extra = items.get(entry['id']) or {}
            label = located(extra.get('name'))
            if label:
                entry['name'] = label
            hand_in.append(entry)

        row = {'id': record['id'], 'name': name}
        description = localized(record.get('description'))
        if description:
            row['description'] = description
        level = properties.get('Quest_ChallengeLevel')
        if isinstance(level, int):
            row['level'] = level
        if hand_in:
            row['hand_in'] = hand_in
        faction = properties.get('Quest_PositiveFaction')
        if isinstance(faction, dict) and faction.get('Quest_FactionDID'):
            ident = faction['Quest_FactionDID']
            entry = {'id': ident,
                     'tier': faction.get('Quest_RepTier')}
            label = located((factions.get(ident) or {}).get('name'))
            if label:
                entry['name'] = label
            row['faction'] = entry
        times = properties.get('Quest_MaxTimesCompletable')
        if isinstance(times, int):
            row['max_times'] = times
        if record.get('objectives'):
            row['objectives'] = record['objectives']
        rows.append(row)

    rows.sort(key=lambda row: (row.get('level') or 0,
                               (row['name'].get('en') or row['name'].get('de') or ''),
                               row['id']))
    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'tasks',
              'count': len(rows),
              'counts': {'tasks': len(rows),
                         'with_item': sum(1 for row in rows if row.get('hand_in')),
                         'with_faction': sum(1 for row in rows if row.get('faction')),
                         'unlimited': sum(1 for row in rows if row.get('max_times') == -1)},
              'tasks': rows}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cache = Path.home() / '.cache/llb-catalogue'
    parser.add_argument('--export', type=Path, required=True,
                        help='the dated client export directory (contains quests.json)')
    parser.add_argument('--items', type=Path, default=cache / 'items.json')
    parser.add_argument('--factions', type=Path, default=cache / 'factions.json')
    parser.add_argument('--output', type=Path, default=cache / 'tasks.json')
    args = parser.parse_args()
    result = build(args.export, args.items, args.factions, args.output)
    print('tasks: %d (%d with a hand-in item, %d with a faction) -> %s'
          % (result['count'], result['counts']['with_item'],
             result['counts']['with_faction'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
