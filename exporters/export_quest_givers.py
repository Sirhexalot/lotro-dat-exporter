"""Names of the entities that bestow quests, in all three languages.

Most givers are NPC records and also appear in the NPC export. Some are quest
objects (bulletin boards, creatures, placeables) that no other neutral export
covers; the client record still carries their `Name`. This export reads every
bestower of the neutral quest export and writes its localized name.

    python3 exporters/export_quest_givers.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --quests ../lotro-data/full-dat-en-de-fr-2026-11-03/quests.json \
        --output ../lotro-data/quest-giver-names.json
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
import re
import sys
from pathlib import Path

from llb.dat.backend import source_for
from llb.dat.properties import Reader

from export_resource_markers import Records, names_of

BESTOW_INDEX = 0
BESTOW_ACTION = 6


def bestowers(quests: list[dict]) -> set[int]:
    found = set()
    for quest in quests:
        properties = quest.get('properties') or {}
        for role in properties.get('Quest_RoleArray') or []:
            if not isinstance(role, dict):
                continue
            if role.get('Quest_ObjectiveIndex') != BESTOW_INDEX:
                continue
            if role.get('QuestDispenser_Action') != BESTOW_ACTION:
                continue
            if role.get('QuestDispenser_NPC'):
                found.add(int(role['QuestDispenser_NPC']) & 0xffffffff)
        for role in properties.get('Quest_BestowalRoles') or []:
            if isinstance(role, dict) and role.get('QuestDispenser_NPC'):
                found.add(int(role['QuestDispenser_NPC']) & 0xffffffff)
    return found


def class_index(source, ident: int) -> int:
    data = source.archive.read(ident)
    if not data:
        return 0
    reader = Reader(data)
    reader.u32()
    return reader.u32()


def gender_of(name: str) -> str | None:
    """The client marks a gender in the name tag (`Carlo Blagrove[mn]`)."""
    match = re.search(r'\[([^\]]*)\]', name)
    if not match:
        return None
    tag = match.group(1).lower()
    if 'm' in tag:
        return 'MALE'
    if 'f' in tag:
        return 'FEMALE'
    return None


def build(client: Path, quests_path: Path) -> dict:
    source = source_for(client, ['de', 'en', 'fr'])
    records = Records(source)
    quests = json.loads(quests_path.read_text(encoding='utf-8'))
    names = {}
    for ident in sorted(bestowers(quests)):
        properties = records.get(ident)
        if properties is None:
            continue
        translated = names_of(properties, source.context)
        if not translated:
            continue
        entry = {'name': translated}
        kind = class_index(source, ident)
        if kind:
            entry['class'] = kind
        title = properties.get('OccupationTitle')
        if title is not None and title.complement is not None:
            title_text = {}
            for language in ('de', 'en', 'fr'):
                text = source.context.text_for(title.complement, language)
                if text:
                    title_text[language] = text
            if title_text:
                entry['title'] = title_text
        value = properties.get('Name')
        info = value.complement if value is not None else None
        display = source.context.text_for(info, 'en') if info is not None else ''
        gender = gender_of(display or '')
        if kind == 1724 and gender:
            entry['gender'] = gender
        names['%08X' % ident] = entry
    return {
        'schema': 1,
        'kind': 'quest-giver-names',
        'count': len(names),
        'givers': names,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    root = Path.home() / 'Developer' / 'Lotro' / 'lotro-data'
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--quests', type=Path,
                        default=root / 'full-dat-en-de-fr-2026-11-03' / 'quests.json')
    parser.add_argument('--output', type=Path,
                        default=root / 'quest-giver-names.json')
    args = parser.parse_args()
    result = build(args.client, args.quests)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('quest giver names: %d givers -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
