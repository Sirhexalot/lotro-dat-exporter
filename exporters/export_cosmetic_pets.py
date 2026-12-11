"""Cosmetic pets: the pet skill, its effect, the companion record and its model.

A cosmetic pet is a class-827 skill with `Skill_Category` 145. The chain is:

* `Skill_Toggle_Effect_List` -> one class-734 effect,
* the effect's `Mod_Array` -> `CosmeticEntity_CosmeticPet_ForwardSource`,
* that class-3698 record carries `CosmeticEntity_Name_Initial`, `Item_Quality`,
  the source text fields the collection panel uses and
  `CosmeticEntity_CosmeticEntity`,
* that class-1723 creature record carries the model's classification
  (`Agent_Genus`, `Agent_Species`, `Agent_Subspecies`, `Agent_Class`,
  `Agent_Alignment`, `Agent_Classification`, `Agent_ClassificationFilter`).

The skill records and the small effect/source records are kept whole. The
creature records are trimmed to their name and those classification fields:
they carry hundreds of combat properties a pet page never shows, and keeping
them would make the file an order of magnitude larger for no gain.

    python3 exporters/export_cosmetic_pets.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/inventory-2026-12-09.tsv \
        --output ../lotro-data/cosmetic-pets-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

SKILL_CLASS = 827
PET_CATEGORY = 145
EFFECT_CLASS = 734
SOURCE_CLASS = 3698
CREATURE_CLASS = 1723
CREATURE_FIELDS = ('Name', 'Agent_Genus', 'Agent_Species', 'Agent_Subspecies',
                   'Agent_Class', 'Agent_Alignment', 'Agent_Classification',
                   'Agent_ClassificationFilter', 'WeenieType')


def forward_sources(effect):
    """The cosmetic companion ids an effect forwards to."""
    found = []
    for entry in (effect.get('properties') or {}).get('Mod_Array') or []:
        if isinstance(entry, dict) and entry.get('CosmeticEntity_CosmeticPet_ForwardSource'):
            found.append(int(entry['CosmeticEntity_CosmeticPet_ForwardSource']))
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()
    languages = args.languages.split(',')

    skill_ids = []
    with Path(args.inventory).open(encoding='utf-8') as handle:
        for line in handle:
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit() and int(parts[1]) == SKILL_CLASS:
                skill_ids.append(parts[0].upper())
    skills, errors = read_records(args.client, languages, sorted(skill_ids))
    if errors:
        raise SystemExit('DAT read failed for skills: %s' % errors[0])
    pets = {ident: row for ident, row in skills.items()
            if row.get('class_index') == SKILL_CLASS
            and (row.get('properties') or {}).get('Skill_Category') == PET_CATEGORY}

    effect_ids = set()
    for row in pets.values():
        for entry in (row['properties'].get('Skill_Toggle_Effect_List') or []):
            if isinstance(entry, dict) and entry.get('Skill_Toggle_Effect'):
                effect_ids.add(int(entry['Skill_Toggle_Effect']))
    effects, errors = read_records(args.client, languages,
                                   ['%08X' % value for value in sorted(effect_ids)])
    if errors:
        raise SystemExit('DAT read failed for pet effects: %s' % errors[0])
    # A toggle effect is class 734, but some pets point at a class-718 record
    # without a Mod_Array; those pets simply have no cosmetic companion record.
    effect_classes = {}
    for row in effects.values():
        effect_classes[row['class_index']] = effect_classes.get(row['class_index'], 0) + 1

    source_ids = set()
    for row in effects.values():
        source_ids.update(forward_sources(row))
    sources, errors = read_records(args.client, languages,
                                   ['%08X' % value for value in sorted(source_ids)])
    if errors:
        raise SystemExit('DAT read failed for companion records: %s' % errors[0])
    sources = {ident: row for ident, row in sources.items()
               if row.get('class_index') == SOURCE_CLASS}

    creature_ids = set()
    for row in sources.values():
        value = (row.get('properties') or {}).get('CosmeticEntity_CosmeticEntity')
        if isinstance(value, int) and value:
            creature_ids.add(value)
    creatures, errors = read_records(args.client, languages,
                                     ['%08X' % value for value in sorted(creature_ids)])
    if errors:
        raise SystemExit('DAT read failed for pet models: %s' % errors[0])
    trimmed = {}
    for ident, row in creatures.items():
        if row.get('class_index') != CREATURE_CLASS:
            raise SystemExit('model %s is class %s' % (ident, row.get('class_index')))
        properties = row.get('properties') or {}
        keep = {key: properties[key] for key in CREATURE_FIELDS if key in properties}
        trimmed[ident] = {'id': row['id'], 'class_index': row['class_index'],
                          'properties': keep}

    result = {'schema': 1, 'kind': 'cosmetic-pets-raw', 'count': len(pets),
              'pets': pets, 'effects': effects, 'sources': sources,
              'creatures': trimmed,
              'counts': {'pets': len(pets), 'effects': len(effects),
                         'sources': len(sources), 'creatures': len(trimmed),
                         'effect_classes': effect_classes}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('cosmetic pets: %d skills, %d effects, %d companions, %d models -> %s'
          % (len(pets), len(effects), len(sources), len(trimmed), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
