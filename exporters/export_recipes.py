#!/usr/bin/env python3

import _path  # noqa: F401  (repository root on sys.path)
"""Export crafting recipes with their results and ingredients from the DAT.

Reads every class-1024 recipe from our own inventory, then resolves the item
names it references. Professions, tiers and UI categories are named from the
neutral files: `lotro-data/enums/enum-names.json` (CraftTier,
CraftingUICategory) and the client's profession records
(`lotro-data/professions-client.json`). No Companion lore directory is read.

Read-only. Writes a new directory with `recipes.json` and a manifest.

Usage:
    python3 exporters/export_recipes.py --client "/path/to/LOTRO" \
        --inventory ../lotro-data/inventory-2026-12-07.tsv \
        --enums ../lotro-data/enums/enum-names.json \
        --professions ../lotro-data/professions-client.json \
        --languages de en fr --output ../lotro-data/rezepte-2026-12-07
"""
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from export_rewards import is_placeholder, run_reader, text_of
from llb.catalogue.names import clean_name
from llb.dat.backend import read_records, weenie_content_id

RECIPE_CLASS = 1024


def enum_names(path, name, languages):
    """Enum code -> label per language, from the neutral enum file."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    table = data.get(name)
    if not table:
        raise ValueError('Missing enum %s in %s' % (name, path))
    names = {}
    for code, entry in table.items():
        if int(code) == 0:
            continue  # the client's "Undef" placeholder
        labels = {}
        for language in languages:
            value = (entry or {}).get(language)
            if value:
                labels[language] = clean_name(value, language)
        # Count sentinels such as "NumTiers" are not labels.
        if labels and not (labels.get('en') or '').startswith('Num'):
            names[int(code)] = labels
    return names


def profession_names(path, languages):
    """Profession id -> label per language, from the client's profession export."""
    data = json.loads(Path(path).read_text(encoding='utf-8')).get('professions') or {}
    names = {}
    for ident, entry in data.items():
        label = entry.get('name') or {}
        localized = {language: clean_name(label.get(language), language)
                     for language in languages if label.get(language)}
        if localized:
            names[ident.upper()] = localized
    return names


def facility_names(records, languages):
    """class-718 Effect_Name of the crafting facility required by a recipe."""
    names = {}
    for ident, row in records.items():
        props = row.get('properties') or {}
        raw = text_of(props.get('Effect_Name'))
        if not raw:
            continue
        localized_names = {language: clean_name(raw.get(language), language)
                           for language in languages if raw.get(language)}
        if localized_names:
            names[ident.upper()] = localized_names
    return names


def cooldown_durations(client, languages):
    """CooldownControl_DurationType -> seconds from the client's CooldownControl."""
    ident = weenie_content_id(client, 'CooldownControl')
    rows, errors = read_records(client, languages, ['%08X' % ident])
    if errors:
        raise ValueError('CooldownControl read failed: %s' % errors[0])
    properties = ((rows.get('%08X' % ident) or {}).get('properties') or {})
    result = {}
    for entry in properties.get('CooldownControl_DurationMapList') or []:
        if not isinstance(entry, dict):
            continue
        kind = entry.get('CooldownControl_DurationType')
        value = entry.get('CooldownControl_DurationValue')
        if isinstance(kind, int) and isinstance(value, (int, float)):
            result[kind] = int(round(float(value)))
    if not result:
        raise ValueError('CooldownControl has no duration map entries')
    return result


def export(recipes, details, professions, tiers, categories, languages, facilities=None,
           cooldowns=None):
    items = {}
    for ident, row in details.items():
        props = row.get('properties') or {}
        name = text_of(props.get('Name'))
        if not name or is_placeholder(name.get('en')):
            continue
        entry = {'n': {lang: name[lang] for lang in languages if name.get(lang)}}
        for key, target in (('Item_Quality', 'q'), ('Item_Level', 'l'),
                            ('Inventory_BindOnAcquire', 'b')):
            value = props.get(key)
            if isinstance(value, int) and value:
                entry[target] = value
        items[ident] = entry

    def ref(value):
        return '%08X' % (value & 0xffffffff) if isinstance(value, int) and value else None

    out = []
    for ident, row in recipes.items():
        props = row.get('properties') or {}
        result = ref(props.get('CraftRecipe_ResultItem'))
        if not result or result not in items:
            continue
        recipe = {'id': ident, 'r': [result, props.get('CraftRecipe_ResultItemQuantity') or 1]}
        critical = ref(props.get('CraftRecipe_CriticalResultItem'))
        if critical:
            recipe['cr'] = [critical, props.get('CraftRecipe_CriticalResultItemQuantity') or 1]
        # A recipe with several outcomes (heraldry, essences) lists one result
        # pair per outcome. Companion's XML keeps the single result as its own
        # block next to the array, so the list starts with that pair.
        multi = []
        for entry in props.get('CraftRecipe_MultiOutputArray') or []:
            if not isinstance(entry, dict):
                continue
            result_id = ref(entry.get('CraftRecipe_ResultItem'))
            if not result_id:
                continue
            multi.append([result_id, ref(entry.get('CraftRecipe_CriticalResultItem'))])
        if multi:
            recipe['mo'] = [[result, critical]] + multi
        profession = ref(props.get('CraftRecipe_Profession'))
        if profession:
            recipe['p'] = profession
        if isinstance(props.get('CraftRecipe_Tier'), int):
            recipe['t'] = props['CraftRecipe_Tier']
        if isinstance(props.get('CraftRecipe_UICategory'), int):
            recipe['c'] = props['CraftRecipe_UICategory']
        if isinstance(props.get('CraftRecipe_CriticalSuccessChance'), (int, float)):
            recipe['ch'] = round(props['CraftRecipe_CriticalSuccessChance'], 4)
        if isinstance(props.get('CraftRecipe_ExecutionTime'), (int, float)):
            recipe['ti'] = round(props['CraftRecipe_ExecutionTime'], 2)
        xp = props.get('CraftRecipe_XPReward')
        if isinstance(xp, int):
            recipe['xp'] = xp
        recipe['gld'] = bool(props.get('CraftRecipe_RequiredCraftGuild'))
        recipe['ot'] = props.get('CraftRecipe_OneTimeRecipe') == 1
        cooldown_key = props.get('CraftRecipe_CooldownDuration')
        if isinstance(cooldown_key, int) and cooldown_key and cooldowns:
            cooldown = cooldowns.get(cooldown_key)
            if cooldown is not None:
                recipe['cd'] = cooldown
        facility = ref(props.get('CraftRecipe_RequiredFacilityEffect'))
        if facility and facilities and facility in facilities:
            recipe['fac'] = facilities[facility]
        for source, target in (('CraftRecipe_IngredientList', 'i'),
                               ('CraftRecipe_OptionalIngredientList', 'o')):
            rows = []
            for entry in props.get(source) or []:
                if not isinstance(entry, dict):
                    continue
                item = ref(entry.get('CraftRecipe_Ingredient'))
                if not item or item not in items:
                    continue
                item_row = [item, entry.get('CraftRecipe_IngredientQuantity') or 1]
                if target == 'o':
                    item_row.append(round(entry.get('CraftRecipe_IngredientCritBonus') or 0, 3))
                rows.append(item_row)
            if rows:
                recipe[target] = rows
        if recipe.get('r') and recipe.get('i'):
            out.append(recipe)

    return {'recipes': out, 'items': items,
            'professions': {k: v for k, v in professions.items() if k},
            'tiers': {str(k): v for k, v in tiers.items()},
            'categories': {str(k): v for k, v in categories.items()}}


def main():
    parser = argparse.ArgumentParser(description='Export crafting recipes from the client DAT.')
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, default=None,
                        help='Unused; the reader is Python now')
    parser.add_argument('--inventory', type=Path, required=True,
                        help='client inventory.tsv')
    parser.add_argument('--enums', type=Path, required=True,
                        help='neutral lotro-data/enums/enum-names.json')
    parser.add_argument('--professions', type=Path, required=True,
                        help="the client's professions-client.json")
    parser.add_argument('--languages', nargs='+', choices=['de', 'en', 'fr'], default=['de'])
    parser.add_argument('--output', type=Path, required=True, help='Must not exist')
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Output directory already exists')
    languages = list(dict.fromkeys(args.languages))

    inventory = args.inventory
    if not inventory.is_file():
        raise ValueError('inventory missing: %s' % inventory)
    ids = [row.split()[0] for row in inventory.read_text().splitlines()
           if len(row.split()) == 2 and int(row.split()[1]) == RECIPE_CLASS]
    if len(ids) < 1000:
        raise ValueError('Implausibly few recipes; refusing')

    import tempfile
    with tempfile.TemporaryDirectory(prefix='lotro-recipes-') as tmp:
        work = Path(tmp)
        recipes = run_reader(args.client, args.libraries, languages, ids, work)
        items = set()
        for row in recipes.values():
            props = row.get('properties') or {}
            for key in ('CraftRecipe_ResultItem', 'CraftRecipe_CriticalResultItem'):
                value = props.get(key)
                if isinstance(value, int) and value:
                    items.add('%08X' % (value & 0xffffffff))
            for entry in props.get('CraftRecipe_MultiOutputArray') or []:
                if not isinstance(entry, dict):
                    continue
                for key in ('CraftRecipe_ResultItem', 'CraftRecipe_CriticalResultItem'):
                    value = entry.get(key)
                    if isinstance(value, int) and value:
                        items.add('%08X' % (value & 0xffffffff))
            for key in ('CraftRecipe_IngredientList', 'CraftRecipe_OptionalIngredientList'):
                for entry in props.get(key) or []:
                    if isinstance(entry, dict) and isinstance(entry.get('CraftRecipe_Ingredient'), int) \
                            and entry['CraftRecipe_Ingredient']:
                        items.add('%08X' % (entry['CraftRecipe_Ingredient'] & 0xffffffff))
        details = run_reader(args.client, args.libraries, languages, sorted(items), work)
        facility_ids = sorted({('%08X' % (props['CraftRecipe_RequiredFacilityEffect'] & 0xffffffff))
                               for row in recipes.values()
                               for props in [row.get('properties') or {}]
                               if isinstance(props.get('CraftRecipe_RequiredFacilityEffect'), int)
                               and props['CraftRecipe_RequiredFacilityEffect']})
        facility_records = (run_reader(args.client, args.libraries, languages, facility_ids, work)
                            if facility_ids else {})
        facilities = facility_names(facility_records, languages)
        cooldowns = cooldown_durations(args.client, languages)

    data = export(recipes, details,
                  profession_names(args.professions, languages),
                  enum_names(args.enums, 'CraftTier', languages),
                  enum_names(args.enums, 'CraftingUICategory', languages),
                  languages, facilities=facilities, cooldowns=cooldowns)
    data['manifest'] = {
        'schema': 1,
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'inventory': args.inventory.name,
        'languages': languages,
        'recipes': len(data['recipes']),
        'items': len(data['items']),
        'label_source': 'client enums (enum-names.json) and professions-client.json',
        'cooldown_source': 'CooldownControl_DurationMapList of the client',
        'backend': 'neutral catalogue inputs',
    }
    args.output.mkdir(parents=False)
    (args.output / 'recipes.json').write_text(
        json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8', newline='\n')
    print(json.dumps(data['manifest'], ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
