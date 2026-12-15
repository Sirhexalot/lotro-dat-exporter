"""Stage 2 for housing: each house with its homestead and its flags.

The raw export holds 227 houses and the 13 neighbourhood templates they name,
plus the class-1952 house list behind each template. This stage keeps what a
page can state: address, description, homestead, house type (the client's
HouseType enum), value tier, premium and kinship flags, characteristic ids
resolved to their trait names and the lot's telepad. Each homestead also
carries the template's plot count (`house_plots`, from `HouseList_HouseArray`)
and its instance rules (`initial_instances`, `rollout_step`,
`occupancy_threshold`). The `FIXME: Add Description` placeholder is dropped
instead of published.

A price is not derived: the client keeps house prices in the HousingControl
record, which this reader does not resolve, so only the value tier is stated.
The total number of live neighbourhood instances is dynamic and not stated by
the template: initial instances and rollout step are spawn parameters, not a
count of existing neighbourhoods.

    python3 -m llb.catalogue.housing \
        --source ../lotro-data/housing-raw.json \
        --enums ../lotro-data/enums/enum-names.json \
        --traits ~/.cache/llb-catalogue/traits.json \
        --output ~/.cache/llb-catalogue/housing.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .names import clean_name
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
PLACEHOLDER = 'FIXME'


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


def build(source, enums_path=None, traits_path=None):
    payload = json.loads(Path(source).read_text(encoding='utf-8'))
    enums = {}
    if enums_path and Path(enums_path).is_file():
        enums = json.loads(Path(enums_path).read_text(encoding='utf-8'))
    trait_names = {}
    if traits_path and Path(traits_path).is_file():
        trait_rows = json.loads(Path(traits_path).read_text(encoding='utf-8')).get('traits') or []
        trait_names = {int(entry['id']): entry.get('name') for entry in trait_rows
                       if isinstance(entry, dict) and entry.get('name')}
    types = enums.get('HouseType') or {}
    raw_templates = payload.get('templates') or {}
    house_lists = payload.get('house_lists') or {}
    templates = {}
    for ident, row in raw_templates.items():
        properties = row.get('properties') or {}
        name = localized(properties.get('NeighborhoodTemplate_Name'))
        if name:
            templates[ident] = name

    def neighbourhood_fields(ident):
        """Client-backed plot and instance parameters of one template."""
        properties = ((raw_templates.get(ident) or {}).get('properties') or {})
        fields = {}
        list_id = properties.get('NeighborhoodTemplate_HouseList')
        if isinstance(list_id, int) and list_id:
            list_row = house_lists.get('%08X' % list_id) or {}
            plots = ((list_row.get('properties') or {}).get('HouseList_HouseArray'))
            if isinstance(plots, list):
                fields['house_plots'] = len(plots)
        for field, key in (('NeighborhoodTemplate_InitialInstances', 'initial_instances'),
                           ('NeighborhoodTemplate_RolloutStep', 'rollout_step')):
            value = properties.get(field)
            if isinstance(value, int):
                fields[key] = value
        threshold = properties.get('NeighborhoodTemplate_OccupancyThresholdPercentage')
        if isinstance(threshold, (int, float)):
            fields['occupancy_threshold'] = threshold
        return fields

    entries, placeholders = {}, 0
    for ident, row in sorted((payload.get('houses') or {}).items()):
        properties = row.get('properties') or {}
        address = localized(properties.get('House_Address'))
        if not address:
            continue
        entry = {'id': int(ident, 16), 'address': address}
        description = localized(properties.get('House_Description'))
        if description and any(PLACEHOLDER in (text or '') for text in description.values()):
            placeholders += 1
        elif description:
            entry['description'] = description
        template = properties.get('House_NeighborhoodTemplate')
        if isinstance(template, int) and template:
            template_id = '%08X' % template
            entry['homestead'] = {'id': int(template_id, 16),
                                  'name': templates.get(template_id)}
        code = properties.get('House_Type')
        if isinstance(code, int) and code:
            entry['type'] = {'code': code, 'name': types.get(str(code))}
        tier = properties.get('House_ValueTier')
        if isinstance(tier, int) and tier:
            entry['value_tier'] = tier
        if properties.get('House_IsPremiumHouse') == 1:
            entry['premium'] = True
        if properties.get('House_IsKinshipHouse') == 1:
            entry['kinship'] = True
        characteristics = [value for value in properties.get('House_CharacteristicArray') or []
                           if isinstance(value, int) and value]
        if characteristics:
            characteristics = sorted(characteristics)
            entry['characteristics'] = characteristics
            named = [{'id': value, 'name': trait_names[value]}
                     for value in characteristics if value in trait_names]
            if named:
                entry['characteristic_traits'] = named
        telepad = properties.get('House_Telepad')
        if isinstance(telepad, str) and telepad:
            entry['telepad'] = telepad
        entries[ident] = entry

    homesteads = {}
    for ident, name in templates.items():
        homestead = {'name': name, 'houses': sum(
            1 for entry in entries.values()
            if (entry.get('homestead') or {}).get('id') == int(ident, 16))}
        homestead.update(neighbourhood_fields(ident))
        homesteads[ident] = homestead

    return {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'housing',
            'count': len(entries), 'houses': entries,
            'homesteads': homesteads,
            'counts': {'houses': len(entries),
                       'homesteads': len(templates),
                       'premium': sum(1 for entry in entries.values() if entry.get('premium')),
                       'kinship': sum(1 for entry in entries.values() if entry.get('kinship')),
                       'with_type_name': sum(1 for entry in entries.values()
                                             if (entry.get('type') or {}).get('name')),
                       'with_characteristic_traits': sum(
                           1 for entry in entries.values() if entry.get('characteristic_traits')),
                       'with_house_plots': sum(
                           1 for homestead in homesteads.values() if 'house_plots' in homestead),
                       'placeholder_descriptions': placeholders}}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--enums', type=Path, default=None)
    parser.add_argument('--traits', type=Path, default=None,
                        help='traits.json of the same build, for characteristic names')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / '.cache/llb-catalogue/housing.json')
    args = parser.parse_args()
    result = build(args.source, args.enums, args.traits)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=0) + '\n',
                           encoding='utf-8', newline='\n')
    print('housing: %(houses)d houses in %(homesteads)d homesteads, %(premium)d premium, '
          '%(kinship)d kinship, %(placeholder_descriptions)d placeholder texts dropped'
          % result['counts'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
