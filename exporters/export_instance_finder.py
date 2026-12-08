"""Export the instance finder's private encounters and localized enum labels.

    python3 exporters/export_instance_finder.py --client CLIENT \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ../lotro-data/instance-finder.json
"""
from __future__ import annotations

import _path  # noqa: F401

import argparse
import json
from pathlib import Path

from llb.dat.backend import DatSource, read_records
from llb.dat.enums import load_enum_entries

CONTROL_CLASS = 2606
TEMPLATE_CLASSES = {1368, 2651}
ENUMS = (
    (587203408, 'WJEncounterCategory'),
    (587203337, 'WJEncounterType'),
    (587203537, 'WJInstanceGroup'),
)


def build(control_rows, template_rows, labels, languages=('en', 'de', 'fr')):
    controls = [row for row in control_rows if row.get('class_index') == CONTROL_CLASS]
    if len(controls) != 1:
        raise ValueError('Exactly one WorldJoinControl required; found %d' % len(controls))
    control = controls[0].get('properties') or {}
    available = control.get('WorldJoin_AvailablePETemplates_Array')
    if not isinstance(available, list):
        raise ValueError('WorldJoin_AvailablePETemplates_Array missing or invalid')
    groups = control.get('WorldJoinControl_InstanceGroups') or []
    battle_ids = [ident for group in groups
                  for ident in group.get('WorldJoinControl_Grouped_Instance_List', [])]
    group_for = {}
    for group in groups:
        label = group.get('WorldJoinControl_Instance_Group_Label')
        for ident in group.get('WorldJoinControl_Grouped_Instance_List', []):
            group_for[ident] = label
    by_id = {}
    for row in template_rows:
        if row.get('class_index') not in TEMPLATE_CLASSES:
            continue
        ident = int(row['id'], 16)
        if ident in by_id:
            raise ValueError('Duplicate finder template: %08X' % ident)
        by_id[ident] = row.get('properties') or {}

    current_ident = [None]

    def localized_label(enum, code):
        if code is None:
            raise ValueError('Missing %s code on finder template %s' %
                             (enum, current_ident[0] or '?'))
        value = (labels.get(enum) or {}).get(int(code))
        if value is None or any(not value.get(lang) for lang in languages):
            raise ValueError('Missing %s label: %s' % (enum, code))
        return {lang: value[lang] for lang in languages}

    instances = []
    for ident in dict.fromkeys(available + battle_ids):
        current_ident[0] = '%08X' % ident
        props = by_id.get(ident)
        if props is None:
            raise ValueError('Missing finder template: %08X' % ident)
        name_value = props.get('PrivateEncounterTemplate_Name') or {}
        name = name_value.get('texts') or {}
        if any(not name.get(lang) for lang in languages):
            raise ValueError('Missing translated name: %08X' % ident)
        category = props.get('WorldJoin_EncounterCategory')
        kind = props.get('WorldJoin_EncounterType')
        group = group_for.get(ident)
        cluster = (localized_label('WJEncounterCategory', category)
                   if category is not None else {})
        quest = props.get('PrivateEncounterTemplate_InstanceQuest')
        bestow = props.get('PrivateEncounterTemplate_QuestToBestow_Array') or []
        description = (props.get('PrivateEncounterTemplate_Description') or {}).get('texts') or {}
        duration = props.get('PrivateEncounterTemplate_LengthDefault')
        instances.append({
            'id': '%08X' % ident,
            'name': {lang: name[lang] for lang in languages},
            'category': category,
            'cluster': cluster,
            'type': kind,
            'type_label': localized_label('WJEncounterType', kind),
            'group': group,
            'group_label': localized_label('WJInstanceGroup', group) if group is not None else {},
            'picker': 'epic_battle' if ident in group_for else 'available',
            'group_sizes': props.get('Skirmish_Template_GroupSizeArray', []),
            'max_players': props.get('PrivateEncounterTemplate_MaxPlayers'),
            'level_min': props.get('Skirmish_Template_MinLevelScale'),
            'level_max': props.get('Skirmish_Template_MaxLevelScale'),
            'difficulties': props.get('Skirmish_Template_DifficultyTierArray', []),
            'quest': '%08X' % (int(quest) & 0xffffffff) if quest else None,
            'quests': ['%08X' % (int(value) & 0xffffffff) for value in bestow if value],
            'description': {lang: description.get(lang) or '' for lang in languages},
            'duration_minutes': (int(duration)
                                 if isinstance(duration, (int, float)) and duration > 0
                                 else None),
        })
    return {'schema': 1, 'source': 'client DAT WorldJoinControl',
            'control_id': controls[0]['id'], 'available_count': len(set(available)),
            'epic_battle_count': len(set(battle_ids)), 'instances': instances}


def read_labels(client, languages):
    with DatSource(client, languages) as source:
        archive = source.archive_for(ENUMS[0][0])
        labels = {}
        for data_id, name in ENUMS:
            entries = load_enum_entries(archive, data_id, source.context)
            labels[name] = {}
            for code, entry in entries.items():
                values = {lang: (entry.text if entry.info is None
                                 else source.context.text_for(entry.info, lang))
                          for lang in languages}
                if any(not text for text in values.values()):
                    raise ValueError('Missing %s label for enum code %s' % (name, code))
                labels[name][code] = values
        return labels


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    languages = tuple(args.languages.split(','))
    wanted_classes = TEMPLATE_CLASSES | {CONTROL_CLASS}
    ids = []
    with args.inventory.open(encoding='utf-8') as handle:
        for line in handle:
            fields = line.split()
            if len(fields) >= 2 and int(fields[1]) in wanted_classes:
                ids.append(fields[0].upper())
    if not ids:
        raise SystemExit('No instance finder records in %s' % args.inventory)
    records, errors = read_records(args.client, languages, ids)
    if errors:
        raise SystemExit('DAT read failed: %s' % errors[0])
    rows = list(records.values())
    result = build(rows, rows, read_labels(args.client, languages), languages)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n',
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('instance finder: %d entries -> %s' % (len(result['instances']), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
