"""Stage 2 for missions: the client's mission templates as their own file.

A mission is a `PrivateEncounterTemplate` (client class 2651) with
`PrivateEncounterTemplate_EncounterType = 1`; `exporters/export_missions.py`
reads those records and this stage turns them into catalogue rows. The same
class also holds the instance finder's templates and two prototypes, so a
record becomes a mission only by that field, never by its name.

What the client states on the mission itself:

* name and description in DE/EN/FR (`..._Name`, `..._Description`)
* `levels`: the band the mission scales to (`Skirmish_Template_MinLevelScale`
  to `..._MaxLevelScale`). A mission has no fixed level, so the band is the
  honest value.
* `group_sizes`, `max_players`, `difficulty_tiers` (the client's arrays)
* `delving_eligible`
* `quest`: the mission's own quest record (`..._InstanceQuest`)

What only the linked quest states, read from the export's `quests.json`:

* `path` (region/zone/category keys, the same keys `instances.json` uses) and
  the resolved `area`, when the zone is a real landscape in the catalogue's
  area tree
* `repeatable` (`Quest_MaxTimesCompletable = -1`), `max_times`, `daily_reset`
* `requires` (level gate, faction, quests, classes, monster play)
* `loot` (a mission monster's drop table)

A field the client does not carry is left out, never written as 0 or
"unknown": missions have no quest giver, no duration and no completion reward
in the client, and those keys do not appear.

    python3 -m llb.catalogue.missions \\
        --source ../lotro-data/missions-raw.json \\
        --export ../lotro-data/full-dat-en-de-fr-2026-12-09 \\
        --catalogue ~/.cache/llb-catalogue/catalogue.json \\
        --items ~/.cache/llb-catalogue/items.json \\
        --output ~/.cache/llb-catalogue-missionen/missions.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from .names import clean_name
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
TEST_NAME = re.compile(r'\b(DNT|TBD)\b')


def localized(value) -> dict:
    """A raw ``{language: text}`` block, cleaned; a missing language stays out."""
    if not isinstance(value, dict):
        return {}
    result = {}
    for language in LANGUAGES:
        text = value.get(language)
        if isinstance(text, str) and text.strip():
            result[language] = clean_name(text, language) or text.strip()
    return result


def identifier(raw) -> str | None:
    try:
        return '%08X' % (int(raw) & 0xffffffff)
    except (TypeError, ValueError):
        return None


def requirements(properties: dict) -> dict:
    """What the quest needs before it can be taken, as the client states it.

    Missions gate almost nothing: of 414 linked quests 16 carry a permission
    blob and it holds a level gate only. The other keys are read the same way
    the barter profiles are, so a future client version needs no new code.
    Every field is optional; a missing property writes nothing.
    """
    permission = properties.get('DefaultPermissionBlobStruct') or {}
    result = {}
    faction = permission.get('Usage_RequiredFaction') or {}
    faction_id = identifier(faction.get('Usage_RequiredFaction_DataID'))
    if faction_id:
        tier = faction.get('Usage_RequiredFaction_Tier')
        result['faction'] = {'id': faction_id,
                             'tier': int(tier) if tier is not None else None}
    minimum = permission.get('Usage_MinLevel')
    if isinstance(minimum, int) and minimum > 0:
        result['min_level'] = minimum
    maximum = permission.get('Usage_MaxLevel')
    if isinstance(maximum, int) and maximum > 0:
        result['max_level'] = maximum
    quests = []
    for entry in permission.get('Usage_QuestRequirements') or []:
        quest = identifier(entry.get('Usage_QuestID'))
        if quest:
            quests.append([quest, entry.get('Usage_QuestStatus'),
                           entry.get('Usage_Operator')])
    if quests:
        result['quests'] = quests
    classes = [int(value) for value in permission.get('Usage_RequiredClassList') or []]
    if classes:
        result['classes'] = classes
    if permission.get('Usage_MonsterPlayerCanUse'):
        result['monster_player'] = True
    return result


def loot(properties: dict, items: dict) -> list:
    """The mission's own drop table: an item from a named mission monster."""
    rows = []
    for entry in properties.get('Quest_LootTable') or []:
        item = identifier(entry.get('Quest_LootItemDID'))
        if not item:
            continue
        row = {'item': item}
        probability = entry.get('Quest_LootItemProbability')
        if isinstance(probability, int):
            row['probability'] = probability
        by_tier = entry.get('Quest_LootItemProbabilityArray')
        if isinstance(by_tier, list) and by_tier:
            row['probability_by_tier'] = by_tier
        monster = identifier(entry.get('Quest_LootMonsterDID'))
        if monster:
            row['monster'] = monster
        genera = entry.get('Quest_LootMonsterGenus_Array')
        if genera:
            row['monster_genera'] = genera
        name = localized((items.get(item) or {}).get('name'))
        if name:
            row['name'] = name
        rows.append(row)
    return rows


def catalogue_rows(path) -> dict:
    """The build's quest rows per language and its area tree, if it is there."""
    if not path or not Path(path).is_file():
        return {}, {}
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    quests = {language: {row['id']: row for row in (data.get('quests') or {}).get(language) or []}
              for language in LANGUAGES}
    areas = {entry['key']: entry.get('labels') or {}
             for entry in data.get('area_tree') or []
             if entry.get('key', '').startswith(('zone:', 'region:'))}
    return quests, areas


def build(source, export, catalogue, items_path=None, factions_path=None, output=None) -> dict:
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    quests = {}
    quest_path = Path(export) / 'quests.json'
    if quest_path.is_file():
        quests = {row['id']: row.get('properties') or {}
                  for row in json.loads(quest_path.read_text(encoding='utf-8'))}
    cat_quests, areas = catalogue_rows(catalogue)
    items = {}
    if items_path and Path(items_path).is_file():
        items = json.loads(Path(items_path).read_text(encoding='utf-8')).get('items') or {}
    factions = {}
    if factions_path and Path(factions_path).is_file():
        raw_factions = (json.loads(Path(factions_path).read_text(encoding='utf-8'))
                        .get('factions') or {})
        entries = raw_factions.values() if isinstance(raw_factions, dict) else raw_factions
        factions = {entry.get('id'): entry for entry in entries}

    rows = {}
    for ident, mission in sorted((raw.get('missions') or {}).items()):
        name = localized(mission.get('name'))
        row = {'id': ident, 'name': name}
        description = localized(mission.get('description'))
        if description:
            row['description'] = description
        quest = mission.get('quest')
        properties = quests.get(quest) or {}
        if quest:
            row['quest'] = quest
        quest_row = (cat_quests.get('de') or {}).get(quest) if quest else None
        if quest_row:
            path = [part['key'] for part in quest_row.get('path') or []]
            if path:
                row['path'] = path
            zone = next((key for key in path
                         if key.startswith('zone:') and key in areas), None)
            if zone is None:
                zone = next((key for key in path
                             if key.startswith('region:') and key in areas), None)
            if zone:
                row['area'] = {'key': zone, 'labels': areas[zone]}
        low, high = mission.get('level_min'), mission.get('level_max')
        if isinstance(low, int) and isinstance(high, int):
            row['levels'] = [low, high]
        for field in ('max_players',):
            if isinstance(mission.get(field), int):
                row[field] = mission[field]
        for field in ('group_sizes', 'difficulty_tiers'):
            if isinstance(mission.get(field), list) and mission[field]:
                row[field] = mission[field]
        if isinstance(mission.get('delving_eligible'), bool):
            row['delving_eligible'] = mission['delving_eligible']
        needed = requirements(properties)
        faction = needed.get('faction')
        if faction and faction['id'] in factions:
            label = localized((factions[faction['id']] or {}).get('name'))
            if label:
                faction['name'] = label
        if needed:
            row['requires'] = needed
        times = properties.get('Quest_MaxTimesCompletable')
        if times == -1:
            row['repeatable'] = True
        elif isinstance(times, int) and times > 0:
            row['max_times'] = times
        if properties.get('Quest_IsDailyGlobalReset') == 1:
            row['daily_reset'] = True
        drops = loot(properties, items)
        if drops:
            row['loot'] = drops
        if quest_row and quest_row.get('hidden'):
            row['hidden'] = True
            row['hidden_reason'] = quest_row.get('hidden_reason') or 'filtered'
        elif TEST_NAME.search(' '.join(name.get(language, '') for language in LANGUAGES)) \
                or 'Quest Test' in (name.get('en') or ''):
            row['hidden'] = True
            row['hidden_reason'] = 'test'
        rows[ident] = row

    def count(predicate) -> int:
        return sum(1 for row in rows.values() if predicate(row))

    result = {
        'schema': SCHEMA,
        'generator_version': __version__,
        'kind': 'missions',
        'count': len(rows),
        'sources': sources(source, Path(export) / 'quests.json', catalogue,
                           items_path, factions_path),
        'counts': {
            'missions': len(rows),
            'with_quest': count(lambda row: 'quest' in row),
            'with_description': count(lambda row: 'description' in row),
            'with_path': count(lambda row: 'path' in row),
            'with_area': count(lambda row: 'area' in row),
            'with_requires': count(lambda row: 'requires' in row),
            'repeatable': count(lambda row: row.get('repeatable')),
            'daily_reset': count(lambda row: row.get('daily_reset')),
            'delving_eligible': count(lambda row: row.get('delving_eligible')),
            'with_loot': count(lambda row: 'loot' in row),
            'hidden': count(lambda row: row.get('hidden')),
            'without_name_de': count(lambda row: 'de' not in row['name']),
            'without_name_en': count(lambda row: 'en' not in row['name']),
            'without_name_fr': count(lambda row: 'fr' not in row['name']),
        },
        'missions': rows,
    }
    if output:
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        temp = output.with_name(output.name + '.new')
        temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n',
                        encoding='utf-8', newline='\n')
        temp.replace(output)
    return result


def sources(*paths) -> dict:
    """sha256 per input file, so the file names the state it was built from."""
    out = {}
    for path in paths:
        if path is None:
            continue
        path = Path(path)
        if path.is_file():
            out[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cache = Path.home() / '.cache/llb-catalogue'
    parser.add_argument('--source', type=Path, required=True,
                        help='missions-raw.json from exporters/export_missions.py')
    parser.add_argument('--export', type=Path, required=True,
                        help='the dated client export directory (contains quests.json)')
    parser.add_argument('--catalogue', type=Path, default=cache / 'catalogue.json',
                        help='catalogue.json of this build, for paths and areas')
    parser.add_argument('--items', type=Path, default=cache / 'items.json')
    parser.add_argument('--factions', type=Path, default=cache / 'factions.json')
    parser.add_argument('--output', type=Path, default=cache / 'missions.json')
    args = parser.parse_args()
    result = build(args.source, args.export, args.catalogue, args.items,
                   args.factions, args.output)
    print('missions: %(missions)d (%(with_area)d with an area, %(with_quest)d with a quest, '
          '%(repeatable)d repeatable) -> %(path)s'
          % {**result['counts'], 'path': args.output})
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
