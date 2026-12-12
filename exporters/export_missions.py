"""Stage 1 for missions: the client's mission templates, read from class 2651.

Class 2651 (`PrivateEncounterTemplate`) is not one thing. In the 09.12.2026
client its 586 records split into three groups:

* **missions** (415): every record carries
  `PrivateEncounterTemplate_EncounterType = 1` and all but a test record a
  `PrivateEncounterTemplate_InstanceQuest`. Their name starts with
  "Mission: …"; `Skirmish_Template_MinLevelScale`/`_MaxLevelScale` hold the
  level band a mission scales to.
* **instances** (170): no `EncounterType`, but the instance finder's
  `WorldJoin_EncounterType` and/or `WorldJoin_EncounterCategory` (names like
  "Ost Elendil"; 166 of them are in `instances.json`, whose 167th entry
  "Muckle: Moria" is a class-1368 record).
* **one prototype**: neither field (`Skirmish: Prototype`).

The 993 class-1368 records are templates of the finder's other kind; none of
them carries `PrivateEncounterTemplate_EncounterType`, so none is a mission.
The field is the discriminator, not the name: three test records show it.

    python3 exporters/export_missions.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-12-09/inventory.tsv \
        --output ../lotro-data/missions-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
import sys
from pathlib import Path

from llb.catalogue.names import clean_name
from llb.dat.backend import read_records

TEMPLATE_CLASS = 2651
INSTANCE_CLASS = 1368
MISSION_ENCOUNTER_TYPE = 1
LANGUAGES = ('de', 'en', 'fr')


def identifier(raw) -> str | None:
    try:
        return '%08X' % (int(raw) & 0xffffffff)
    except (TypeError, ValueError):
        return None


def clean_texts(value) -> dict:
    """A localized string property as ``{language: text}``, markup stripped."""
    if not isinstance(value, dict):
        return {}
    texts = value.get('texts') or {}
    return {language: clean_name(text, language)
            for language, text in sorted(texts.items())
            if language in LANGUAGES and isinstance(text, str) and text.strip()}


def mission_record(row: dict) -> dict:
    """One class-2651 mission record, reduced to the fields the client states."""
    properties = row.get('properties') or {}
    record = {'id': row['id'], 'name': clean_texts(properties.get('PrivateEncounterTemplate_Name'))}
    description = (properties.get('PrivateEncounterTemplate_Description') or {}).get('texts') or {}
    description = {language: text for language, text in sorted(description.items())
                   if language in LANGUAGES and isinstance(text, str) and text.strip()}
    if description:
        record['description'] = description
    quest = identifier(properties.get('PrivateEncounterTemplate_InstanceQuest'))
    if quest:
        record['quest'] = quest
    for field, key in (('Skirmish_Template_MinLevelScale', 'level_min'),
                       ('Skirmish_Template_MaxLevelScale', 'level_max'),
                       ('PrivateEncounterTemplate_MaxPlayers', 'max_players')):
        value = properties.get(field)
        if isinstance(value, int):
            record[key] = value
    for field, key in (('Skirmish_Template_GroupSizeArray', 'group_sizes'),
                       ('Skirmish_Template_DifficultyTierArray', 'difficulty_tiers')):
        value = properties.get(field)
        if isinstance(value, list) and value:
            record[key] = value
    delving = properties.get('Quest_IsDelvingEligible')
    if isinstance(delving, int):
        record['delving_eligible'] = delving == 1
    milestone = properties.get('PrivateEncounterTemplate_InstanceMilestone')
    if isinstance(milestone, str) and milestone:
        record['milestone'] = milestone
    layer = properties.get('PrivateEncounterTemplate_ContentLayer')
    if isinstance(layer, int):
        record['content_layer'] = layer
    return record


def build(rows: list[dict]) -> dict:
    """Split the template records into missions, finder instances and prototypes."""
    missions, instances, others = {}, [], []
    ignored = without_name = 0
    for row in rows:
        if row.get('class_index') == INSTANCE_CLASS:
            ignored += 1                      # no EncounterType field in class 1368
            continue
        if row.get('class_index') != TEMPLATE_CLASS:
            continue
        properties = row.get('properties') or {}
        if properties.get('PrivateEncounterTemplate_EncounterType') == MISSION_ENCOUNTER_TYPE:
            record = mission_record(row)
            if record['name']:
                missions[record['id']] = record
            else:
                without_name += 1
            continue
        if 'WorldJoin_EncounterCategory' in properties or 'WorldJoin_EncounterType' in properties:
            instances.append(row['id'])
        else:
            others.append(row['id'])
    return {
        'schema': 1,
        'source': 'client DAT class 2651 (PrivateEncounterTemplate)',
        'count': len(missions),
        'counts': {
            'class_2651': len(missions) + len(instances) + len(others) + without_name,
            'missions': len(missions),
            'instances': len(instances),
            'prototypes': len(others),
            'class_1368_ignored': ignored,
            'without_name': without_name,
        },
        'prototype_ids': others,
        'missions': missions,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True,
                        help='inventory.tsv of the same client export')
    parser.add_argument('--languages', default='en,de,fr')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/missions-raw.json')
    args = parser.parse_args()
    ids = []
    with args.inventory.open(encoding='utf-8') as handle:
        for line in handle:
            fields = line.split()
            if len(fields) >= 2 and int(fields[1]) in (TEMPLATE_CLASS, INSTANCE_CLASS):
                ids.append(fields[0].upper())
    if not ids:
        raise SystemExit('No private encounter records in %s' % args.inventory)
    records, errors = read_records(args.client, tuple(args.languages.split(',')), ids)
    if errors:
        raise SystemExit('DAT read failed: %s' % errors[0])
    result = build(list(records.values()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n',
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    counts = result['counts']
    print('missions: %(missions)d, instances: %(instances)d, prototypes: %(prototypes)d, '
          'class 1368 ignored: %(class_1368_ignored)d -> %(path)s'
          % {**counts, 'path': args.output})
    return 0


if __name__ == '__main__':
    sys.exit(main())
