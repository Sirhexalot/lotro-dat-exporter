#!/usr/bin/env python3

import _path  # noqa: F401  (repository root on sys.path)
"""Export crafting recipes with their results and ingredients from the DAT.

Reads every class-1024 recipe from our own inventory, then resolves the item
names it references. Professions, tiers and UI categories are named with the
client's own labels (LOTRO Companion's lore data), the same source the site
already uses for map names.

Read-only. Writes a new directory with `recipes.json` and a manifest.

Usage:
    python3 exporters/export_recipes.py --client "/path/to/LOTRO" --libraries "/path/to/jars" \
        --export ./full-dat-en-de-fr-2026-11-03 \
        --lore "/path/to/lore" --languages de en fr --output ../rezeptexport-2026-11-06
"""
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from export_rewards import is_placeholder, run_reader, text_of

RECIPE_CLASS = 1024


def enum_names(lore, name, languages):
    """Enum code -> label per language, from the client's enums and labels."""
    source = lore / 'enums' / (name + '.xml')
    if not source.is_file():
        raise ValueError('Missing enum: %s' % source)
    keys = {}
    for code, key in re.findall(r'<entry code="(\d+)" name="([^"]*)"',
                                source.read_text(encoding='utf-8')):
        keys[int(code)] = key
    names = {}
    for language in languages:
        labels = lore / 'labels' / language / ('enum-' + name + '.xml')
        if not labels.is_file():
            raise ValueError('Missing enum labels: %s' % labels)
        found = dict(re.findall(r'<label key="([^"]*)" value="([^"]*)"',
                                labels.read_text(encoding='utf-8')))
        for code, key in keys.items():
            value = found.get(key)
            if value:
                names.setdefault(code, {})[language] = value
    return names


def profession_names(lore, languages):
    """Profession id -> label per language. The labels file keys professions in
    decimal, so both decimal and eight-digit hex are accepted."""
    names = {}
    for language in languages:
        path = lore / 'labels' / language / 'crafting.xml'
        if not path.is_file():
            raise ValueError('Missing crafting labels: %s' % path)
        for key, value in re.findall(r'<label key="([^"]*)" value="([^"]*)"',
                                     path.read_text(encoding='utf-8')):
            ident = None
            if key.isdigit():
                ident = '%08X' % (int(key) & 0xffffffff)
            elif re.fullmatch(r'[0-9A-Fa-f]{8}', key):
                ident = key.upper()
            if ident:
                names.setdefault(ident, {})[language] = value
    return names


def export(recipes, details, professions, tiers, categories, languages):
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
    parser.add_argument('--libraries', type=Path, required=True)
    parser.add_argument('--export', type=Path, required=True, help='Export with inventory.tsv')
    parser.add_argument('--lore', type=Path, required=True, help="Companion's data/lore directory")
    parser.add_argument('--languages', nargs='+', choices=['de', 'en', 'fr'], default=['de'])
    parser.add_argument('--output', type=Path, required=True, help='Must not exist')
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Output directory already exists')
    languages = list(dict.fromkeys(args.languages))

    inventory = args.export / 'inventory.tsv'
    if not inventory.is_file():
        raise ValueError('inventory.tsv missing in %s' % args.export)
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

    data = export(recipes, details,
                  profession_names(args.lore, languages),
                  enum_names(args.lore, 'CraftTier', languages),
                  enum_names(args.lore, 'CraftingUICategory', languages),
                  languages)
    data['manifest'] = {
        'schema': 1,
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'export': args.export.name,
        'languages': languages,
        'recipes': len(data['recipes']),
        'items': len(data['items']),
        'label_source': 'client enums and LOTRO Companion lore labels',
        'backend': 'neutral catalogue inputs',
    }
    args.output.mkdir(parents=False)
    (args.output / 'recipes.json').write_text(
        json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(json.dumps(data['manifest'], ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
