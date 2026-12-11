"""Stage 2 for cosmetic pets: the pet, its companion and its model.

The raw export holds the 626 pet skills, their effects, the class-3698
companion records and the trimmed class-1723 model records. This stage joins
them into one entry per pet: name and description, where it comes from
(`Collection_Piece_SourceDesc`), the hidden/store flags, the companion's
initial name and quality, the model's classification through the client's own
Genus/Species/SubSpecies/Alignment/CharacterClass enums, and the collections
whose piece list names the pet skill.

Nothing is guessed: a classification value the enum does not know stays a
number, and a pet without a companion record keeps the fields it has.

    python3 -m llb.catalogue.cosmetic_pets \
        --source ../lotro-data/cosmetic-pets-raw.json \
        --collections ~/.cache/llb-catalogue/collections.json \
        --enums ../lotro-data/enums/enum-names.json \
        --output ~/.cache/llb-catalogue/cosmetic-pets.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .names import clean_name
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
CLASSIFICATION = (('Agent_Genus', 'Genus', 'genus'),
                  ('Agent_Species', 'Species', 'species'),
                  ('Agent_Subspecies', 'SubSpecies', 'subspecies'),
                  ('Agent_Alignment', 'Alignment', 'alignment'),
                  ('Agent_Class', 'CharacterClass', 'class'))


def localized(value):
    if not isinstance(value, dict):
        return None
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    default = value.get('value')
    result = {}
    for language in LANGUAGES:
        text = clean_name(texts.get(language) or default or '', language)
        result[language] = text or None
    return result if any(result.values()) else None


def collections_of(collections_path):
    """Pet skill id -> the collections that list it."""
    found = {}
    if not collections_path or not Path(collections_path).is_file():
        return found
    payload = json.loads(Path(collections_path).read_text(encoding='utf-8'))
    for entry in payload.get('collections') or []:
        for piece in entry.get('pieces') or []:
            found.setdefault(str(piece), []).append(
                {'id': entry['id'], 'name': entry.get('name'), 'tab': entry.get('tab')})
    return found


def companion_of(effect):
    for entry in (effect.get('properties') or {}).get('Mod_Array') or []:
        if isinstance(entry, dict) and entry.get('CosmeticEntity_CosmeticPet_ForwardSource'):
            return '%08X' % entry['CosmeticEntity_CosmeticPet_ForwardSource']
    return None


def build(source, collections_path=None, enums_path=None):
    payload = json.loads(Path(source).read_text(encoding='utf-8'))
    effects = payload.get('effects') or {}
    sources = payload.get('sources') or {}
    creatures = payload.get('creatures') or {}
    enums = {}
    if enums_path and Path(enums_path).is_file():
        enums = json.loads(Path(enums_path).read_text(encoding='utf-8'))
    collections = collections_of(collections_path)

    entries, missing_companion, missing_model = {}, 0, 0
    for ident, row in sorted((payload.get('pets') or {}).items()):
        properties = row.get('properties') or {}
        name = localized(properties.get('Skill_Name'))
        if not name:
            continue
        entry = {'id': int(ident, 16), 'name': name}
        description = localized(properties.get('Skill_Desc'))
        if description:
            entry['description'] = description
        text = localized(properties.get('Collection_Piece_SourceDesc'))
        if text:
            entry['source_text'] = text
        if properties.get('Collection_Hide_Entry') == 1:
            entry['hidden'] = True
        store = properties.get('Collection_Webstore_Item')
        if isinstance(store, int) and store:
            entry['store'] = True
        if isinstance(properties.get('Skill_Icon'), int) and properties['Skill_Icon']:
            entry['icon'] = properties['Skill_Icon']
        if isinstance(properties.get('Skill_LargeIcon'), int) and properties['Skill_LargeIcon']:
            entry['large_icon'] = properties['Skill_LargeIcon']

        companion = None
        for link in properties.get('Skill_Toggle_Effect_List') or []:
            if not isinstance(link, dict) or not link.get('Skill_Toggle_Effect'):
                continue
            effect = effects.get('%08X' % link['Skill_Toggle_Effect'])
            if effect:
                companion = companion_of(effect)
                if companion:
                    break
        record = sources.get(companion) if companion else None
        if record:
            companion_properties = record.get('properties') or {}
            initial = localized(companion_properties.get('CosmeticEntity_Name_Initial'))
            if initial:
                entry['initial_name'] = initial
            quality = companion_properties.get('Item_Quality')
            if isinstance(quality, int) and quality:
                entry['quality'] = quality
            model = companion_properties.get('CosmeticEntity_CosmeticEntity')
            creature = creatures.get('%08X' % model) if isinstance(model, int) and model else None
            if creature:
                model_properties = creature.get('properties') or {}
                classification = {}
                for field, enum_name, key in CLASSIFICATION:
                    value = model_properties.get(field)
                    if not isinstance(value, int):
                        continue
                    label = (enums.get(enum_name) or {}).get(str(value))
                    classification[key] = {'code': value, 'name': label}
                model_name = localized(model_properties.get('Name'))
                if model_name:
                    classification['name'] = model_name
                if classification:
                    entry['creature'] = classification
            else:
                missing_model += 1
        else:
            missing_companion += 1

        in_sets = collections.get(ident) or collections.get(str(int(ident, 16)))
        if in_sets:
            entry['collections'] = in_sets
        entries[ident] = entry

    return {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'cosmetic-pets',
            'count': len(entries), 'pets': entries,
            'counts': {'pets': len(entries),
                       'hidden': sum(1 for entry in entries.values() if entry.get('hidden')),
                       'store': sum(1 for entry in entries.values() if entry.get('store')),
                       'with_source_text': sum(1 for entry in entries.values()
                                               if entry.get('source_text')),
                       'with_companion': len(entries) - missing_companion,
                       'with_model': sum(1 for entry in entries.values() if entry.get('creature')),
                       'in_collections': sum(1 for entry in entries.values()
                                             if entry.get('collections')),
                       'missing_companion': missing_companion,
                       'missing_model': missing_model}}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--collections', type=Path, default=None)
    parser.add_argument('--enums', type=Path, default=None)
    parser.add_argument('--output', type=Path,
                        default=Path.home() / '.cache/llb-catalogue/cosmetic-pets.json')
    args = parser.parse_args()
    result = build(args.source, args.collections, args.enums)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=0) + '\n',
                           encoding='utf-8', newline='\n')
    counts = result['counts']
    print('cosmetic pets: %(pets)d, %(with_model)d with model, %(in_collections)d in collections, '
          '%(store)d store, %(hidden)d hidden, missing %(missing_companion)d/%(missing_model)d'
          % counts)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
