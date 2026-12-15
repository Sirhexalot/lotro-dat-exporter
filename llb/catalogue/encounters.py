"""Stage 2 for encounters: every client encounter template of classes 2651 and 1368.

`encounters-raw.json` (`exporters/export_encounters.py`) keeps all 1,579 client
records: 586 of class 2651 and 993 of class 1368. This stage turns them into one
neutral entity without changing `instances.json` or `missions.json`:

* `kind` is the documented structural split, not a game label:
  `mission` (`PrivateEncounterTemplate_EncounterType == 1`, 415),
  `finder_instance` (`WorldJoin_EncounterCategory` or
  `WorldJoin_EncounterType` present, 173), `prototype` (class 2651 without
  either, 1) and `private_instance` (class 1368 without WorldJoin fields, 990).
  All 415 mission ids are the records of `missions.json`; `instances.json`
  selects 167 of the 173 finder templates through `WorldJoinControl`.
* `name` and `description` in DE/EN/FR (`PrivateEncounterTemplate_Name` /
  `_Description`, cleaned with `clean_name`; a missing language is omitted and
  four class-1368 records have no description text at all).
* `encounter_type` is the raw `PrivateEncounterTemplate_EncounterType` (1 on
  the 415 missions).
* `type`/`type_label` (`WorldJoin_EncounterType` through `WJEncounterType`) and
  `cluster_id`/`cluster` (`WorldJoin_EncounterCategory` through
  `WJEncounterCategory`) come from the enum labels stored in the raw export.
  Code 0 is a valid code and keeps its `Undef` label.
* `group_sizes` (`Skirmish_Template_GroupSizeArray`), `max_players`
  (`PrivateEncounterTemplate_MaxPlayers`), `levels` (`Skirmish_Template_
  MinLevelScale`/`_MaxLevelScale`) and `difficulty_tiers`
  (`Skirmish_Template_DifficultyTierArray`).
* linked quests: `quest` (`PrivateEncounterTemplate_InstanceQuest`), `quests`
  (`PrivateEncounterTemplate_QuestToBestow_Array`), plus the other evidenced
  references `featured_instance` (`..._FeaturedInstance_Cap_Quest` /
  `_NonCap_Quest`), `associated_quests` (`..._AssociatedQuest_List`),
  `random_bestowal_quests` (`..._RandomBestowalQuests_Array`) and `epic_quest`
  (`..._EpicQuestInfo`). All quest ids are 8-digit hex strings.
* `duration_minutes` (`PrivateEncounterTemplate_LengthDefault`, positive values
  only; 21 records carry -1 and stay absent), `delving_eligible`
  (`Quest_IsDelvingEligible`, 414 records, including false), `content_layer`,
  `milestone` (`PrivateEncounterTemplate_InstanceMilestone`) and
  `public_instance` (`PrivateEncounterTemplate_PublicInstance == 1`).
* `hidden`/`hidden_reason`: a template is hidden when its linked quest is a
  hidden catalogue row (reason from the catalogue, matching `missions.json`),
  or when its localized name carries a test marker (`DNT`, `TBD`, `TEST`,
  `Test`, `PVMP_TEST`, `Quest Test`) / `Prototype`, or its description carries
  `DNT`/`TBD`. Test markers give `test`, prototypes give `prototype`.

Internal runtime properties (teleport positions, landblock arrays, VO ids,
permission blobs, award tables, event controls and similar DIDs) are not part
of this entity; they stay in `encounters-raw.json`.

    python3 -m llb.catalogue.encounters \\
        --source ../lotro-data/encounters-raw.json \\
        --catalogue ~/.cache/llb-catalogue/catalogue.json \\
        --output ~/.cache/llb-catalogue/encounters.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from .names import clean_name
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
TEMPLATE_CLASS = 2651
INSTANCE_CLASS = 1368
MISSION_ENCOUNTER_TYPE = 1

TEST_NAME = re.compile(r'\b(?:DNT|TBD|TEST|Test)\b|PVMP_TEST')
PROTOTYPE_NAME = re.compile(r'\bPrototype\b', re.IGNORECASE)
TEST_DESCRIPTION = re.compile(r'\b(?:DNT|TBD)\b|PVMP_TEST')


def localized(value):
    """A client text property as DE/EN/FR, cleaned; an absent language stays out."""
    if not isinstance(value, dict):
        return {}
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    result = {}
    for language in LANGUAGES:
        text = texts.get(language)
        if isinstance(text, str) and text.strip():
            text = clean_name(text, language)
            if text:
                result[language] = text
    return result


def identifier(raw):
    try:
        value = int(raw) & 0xffffffff
    except (TypeError, ValueError):
        return None
    return '%08X' % value if value else None


def identifiers(values):
    result, seen = [], set()
    if isinstance(values, (list, tuple)):
        for value in values:
            ident = identifier(value)
            if ident and ident not in seen:
                seen.add(ident)
                result.append(ident)
    return result


def enum_label(labels, enum, code):
    """Resolve one client enum code from the raw export's label table."""
    table = labels.get(enum) or {}
    value = table.get(str(code))
    if value is None:
        value = table.get(code)
    if not isinstance(value, dict):
        return {}
    return {language: value[language].strip()
            for language in LANGUAGES
            if isinstance(value.get(language), str) and value[language].strip()}


def kind_of(class_index, properties):
    if class_index == TEMPLATE_CLASS and \
            properties.get('PrivateEncounterTemplate_EncounterType') == MISSION_ENCOUNTER_TYPE:
        return 'mission'
    if isinstance(properties.get('WorldJoin_EncounterCategory'), int) or \
            isinstance(properties.get('WorldJoin_EncounterType'), int):
        return 'finder_instance'
    if class_index == TEMPLATE_CLASS:
        return 'prototype'
    return 'private_instance'


def hidden_reason(name, description, linked_reason):
    if linked_reason:
        return linked_reason
    names = ' | '.join(name.values())
    descriptions = ' | '.join(description.values())
    if PROTOTYPE_NAME.search(names):
        return 'prototype'
    if TEST_NAME.search(names) or TEST_DESCRIPTION.search(descriptions):
        return 'test'
    return None


def quest_hidden(catalogue_path):
    """quest id -> hidden reason, from the build's own catalogue."""
    if not catalogue_path or not Path(catalogue_path).is_file():
        return {}
    payload = json.loads(Path(catalogue_path).read_text(encoding='utf-8'))
    rows = (payload.get('quests') or {}).get('de') or []
    result = {}
    for row in rows:
        if row.get('hidden'):
            result[row['id']] = row.get('hidden_reason') or 'filtered'
    return result


def random_bestowal(value):
    groups = []
    if not isinstance(value, list):
        return groups
    for entry in value:
        if not isinstance(entry, dict):
            continue
        group = {}
        count = entry.get('PrivateEncounterTemplate_NumQuestsToBestow')
        if isinstance(count, int):
            group['count'] = count
        quests = identifiers(entry.get('PrivateEncounterTemplate_QuestToBestow_Array'))
        if quests:
            group['quests'] = quests
        if group:
            groups.append(group)
    return groups


def encounter_record(ident, row, labels, hidden_quests):
    properties = row.get('properties') or {}
    class_index = row.get('class_index')
    name = localized(properties.get('PrivateEncounterTemplate_Name'))
    description = localized(properties.get('PrivateEncounterTemplate_Description'))
    kind = kind_of(class_index, properties)

    record = {'id': ident, 'class_index': class_index, 'kind': kind}
    if name:
        record['name'] = name
    if description:
        record['description'] = description

    encounter_type = properties.get('PrivateEncounterTemplate_EncounterType')
    if isinstance(encounter_type, int):
        record['encounter_type'] = encounter_type

    worldjoin_type = properties.get('WorldJoin_EncounterType')
    if isinstance(worldjoin_type, int):
        record['type'] = worldjoin_type
        label = enum_label(labels, 'WJEncounterType', worldjoin_type)
        if label:
            record['type_label'] = label
    category = properties.get('WorldJoin_EncounterCategory')
    if isinstance(category, int):
        record['cluster_id'] = str(category)
        label = enum_label(labels, 'WJEncounterCategory', category)
        if label:
            record['cluster'] = label

    group_sizes = properties.get('Skirmish_Template_GroupSizeArray')
    if isinstance(group_sizes, list) and group_sizes:
        record['group_sizes'] = group_sizes
    max_players = properties.get('PrivateEncounterTemplate_MaxPlayers')
    if isinstance(max_players, int):
        record['max_players'] = max_players
    level_min = properties.get('Skirmish_Template_MinLevelScale')
    level_max = properties.get('Skirmish_Template_MaxLevelScale')
    if isinstance(level_min, int) and isinstance(level_max, int):
        record['levels'] = [level_min, level_max]
    tiers = properties.get('Skirmish_Template_DifficultyTierArray')
    if isinstance(tiers, list) and tiers:
        record['difficulty_tiers'] = tiers

    quest = identifier(properties.get('PrivateEncounterTemplate_InstanceQuest'))
    if quest:
        record['quest'] = quest
    quests = identifiers(properties.get('PrivateEncounterTemplate_QuestToBestow_Array'))
    if quests:
        record['quests'] = quests
    cap = identifier(properties.get('PrivateEncounterTemplate_FeaturedInstance_Cap_Quest'))
    non_cap = identifier(properties.get('PrivateEncounterTemplate_FeaturedInstance_NonCap_Quest'))
    if cap or non_cap:
        featured = {}
        if cap:
            featured['cap_quest'] = cap
        if non_cap:
            featured['non_cap_quest'] = non_cap
        record['featured_instance'] = featured
    associated = identifiers(properties.get('PrivateEncounterTemplate_AssociatedQuest_List'))
    if associated:
        record['associated_quests'] = associated
    random_groups = random_bestowal(
        properties.get('PrivateEncounterTemplate_RandomBestowalQuests_Array'))
    if random_groups:
        record['random_bestowal_quests'] = random_groups
    epic = properties.get('PrivateEncounterTemplate_EpicQuestInfo')
    if isinstance(epic, dict):
        epic_quest = identifier(epic.get('PrivateEncounterTemplate_EpicQuest'))
        if epic_quest:
            item = {'quest': epic_quest}
            objective = epic.get('PrivateEncounterTemplate_EpicQuestObjective')
            if isinstance(objective, int):
                item['objective'] = objective
            record['epic_quest'] = item

    duration = properties.get('PrivateEncounterTemplate_LengthDefault')
    if isinstance(duration, (int, float)) and duration > 0:
        record['duration_minutes'] = int(duration)
    delving = properties.get('Quest_IsDelvingEligible')
    if isinstance(delving, int):
        record['delving_eligible'] = delving == 1
    content_layer = properties.get('PrivateEncounterTemplate_ContentLayer')
    if isinstance(content_layer, int):
        record['content_layer'] = content_layer
    milestone = properties.get('PrivateEncounterTemplate_InstanceMilestone')
    if isinstance(milestone, str) and milestone:
        record['milestone'] = milestone
    if properties.get('PrivateEncounterTemplate_PublicInstance') == 1:
        record['public_instance'] = True

    reason = hidden_reason(name, description, hidden_quests.get(quest) if quest else None)
    if reason:
        record['hidden'] = True
        record['hidden_reason'] = reason
    return record


def sources(*paths):
    out = {}
    for path in paths:
        if path is None:
            continue
        path = Path(path)
        if path.is_file():
            out[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def build(source, catalogue_path=None, output=None):
    payload = json.loads(Path(source).read_text(encoding='utf-8'))
    labels = payload.get('labels') or {}
    hidden_quests = quest_hidden(catalogue_path)
    rows = {}
    for ident, row in sorted((payload.get('records') or {}).items()):
        rows[ident] = encounter_record(ident, row, labels, hidden_quests)

    def count(predicate):
        return sum(1 for row in rows.values() if predicate(row))

    kinds = Counter(row['kind'] for row in rows.values())
    classes = Counter(row['class_index'] for row in rows.values())
    hidden_reasons = Counter(row.get('hidden_reason') for row in rows.values()
                             if row.get('hidden'))
    result = {
        'schema': SCHEMA,
        'generator_version': __version__,
        'kind': 'encounters',
        'count': len(rows),
        'sources': sources(source, catalogue_path),
        'counts': {
            'templates': len(rows),
            'class_2651': classes.get(TEMPLATE_CLASS, 0),
            'class_1368': classes.get(INSTANCE_CLASS, 0),
            'missions': kinds.get('mission', 0),
            'finder_instances': kinds.get('finder_instance', 0),
            'prototypes': kinds.get('prototype', 0),
            'private_instances': kinds.get('private_instance', 0),
            'with_name': count(lambda row: len(row.get('name') or {}) == 3),
            'with_description': count(lambda row: bool(row.get('description'))),
            'with_type': count(lambda row: 'type' in row),
            'with_cluster': count(lambda row: 'cluster_id' in row),
            'with_group_sizes': count(lambda row: 'group_sizes' in row),
            'with_max_players': count(lambda row: 'max_players' in row),
            'with_levels': count(lambda row: 'levels' in row),
            'with_difficulty_tiers': count(lambda row: 'difficulty_tiers' in row),
            'with_quest': count(lambda row: 'quest' in row),
            'with_quests': count(lambda row: 'quests' in row),
            'with_duration': count(lambda row: 'duration_minutes' in row),
            'with_delving_eligible': count(lambda row: 'delving_eligible' in row),
            'delving_eligible': count(lambda row: row.get('delving_eligible') is True),
            'hidden': count(lambda row: row.get('hidden') is True),
            'hidden_reasons': dict(sorted(hidden_reasons.items())),
        },
        'encounters': rows,
    }
    if output:
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        temp = output.with_name(output.name + '.new')
        temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n',
                        encoding='utf-8', newline='\n')
        temp.replace(output)
    return result


def main():
    cache = Path.home() / '.cache/llb-catalogue'
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path, required=True,
                        help='encounters-raw.json from exporters/export_encounters.py')
    parser.add_argument('--catalogue', type=Path, default=cache / 'catalogue.json')
    parser.add_argument('--output', type=Path, default=cache / 'encounters.json')
    args = parser.parse_args()
    result = build(args.source, args.catalogue, args.output)
    print('encounters: %(templates)d (%(missions)d missions, %(finder_instances)d finder, '
          '%(prototypes)d prototypes, %(private_instances)d private), %(hidden)d hidden '
          '-> %(path)s' % {**result['counts'], 'path': args.output})
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
