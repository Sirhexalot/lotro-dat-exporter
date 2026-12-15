"""Stage 2 for recipes: the recipe export as a neutral, readable catalogue.

The export already carries the profession, tier and category labels; this module
renames the compact recipe keys and keeps every value. Item labels used by
recipes stay in the same file, because they are the recipe's display names.

    python3 -m llb.catalogue.recipes \
        --source ~/Developer/Lotro/lotro-data/rezepte-2026-12-07/recipes.json \
        --output ~/.cache/llb-catalogue
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .edges import vocabulary
from .. import __version__

SCHEMA = 1


def item_to_catalogue(record):
    out = {}
    if 'n' in record:
        out['name'] = record['n']
    if 'q' in record:
        out['quality'] = record['q']
    if 'l' in record:
        out['item_level'] = record['l']
    for key, value in record.items():
        if key not in ('n', 'q', 'l'):
            out[key] = value
    return out


def item_to_source(record):
    out = {}
    if 'name' in record:
        out['n'] = record['name']
    if 'quality' in record:
        out['q'] = record['quality']
    if 'item_level' in record:
        out['l'] = record['item_level']
    for key, value in record.items():
        if key not in ('name', 'quality', 'item_level'):
            out[key] = value
    return out


def recipe_to_catalogue(recipe):
    out = {'id': recipe['id']}
    simple = (('r', 'result'), ('cr', 'critical_result'), ('p', 'profession'),
              ('t', 'tier'), ('c', 'category'), ('ch', 'critical_chance'),
              ('ti', 'duration'), ('cd', 'cooldown'), ('xp', 'xp'), ('gld', 'guild'),
              ('ot', 'one_time'), ('fac', 'facility'))
    for compact, readable in simple:
        if compact in recipe:
            out[readable] = recipe[compact]
    if 'i' in recipe:
        out['ingredients'] = [{'item_id': row[0], 'quantity': row[1]}
                              for row in recipe['i']]
    if 'mo' in recipe:
        out['outputs'] = [[result, critical] for result, critical in recipe['mo']]
    if 'o' in recipe:
        out['optional_ingredients'] = [
            {'item_id': row[0], 'quantity': row[1],
             **({'chance': row[2]} if len(row) > 2 else {})}
            for row in recipe['o']]
    return out


def recipe_to_source(recipe):
    out = {'id': recipe['id']}
    for readable, compact in (('result', 'r'), ('critical_result', 'cr'),
                              ('profession', 'p'), ('tier', 't'),
                              ('category', 'c'), ('critical_chance', 'ch'),
                              ('duration', 'ti'), ('cooldown', 'cd'), ('xp', 'xp'), ('guild', 'gld'),
                              ('one_time', 'ot'), ('facility', 'fac')):
        if readable in recipe:
            out[compact] = recipe[readable]
    if 'outputs' in recipe:
        out['mo'] = [[result, critical] for result, critical in recipe['outputs']]
    if 'ingredients' in recipe:
        out['i'] = [[row['item_id'], row['quantity']] for row in recipe['ingredients']]
    if 'optional_ingredients' in recipe:
        out['o'] = [[row['item_id'], row['quantity']]
                    + ([row['chance']] if 'chance' in row else [])
                    for row in recipe['optional_ingredients']]
    return out


def build(source, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    recipes = raw.get('recipes') or []
    catalogue = {
        'schema': SCHEMA,
        'generator_version': __version__,
        'kind': 'recipes',
        'count': len(recipes),
        'manifest': raw.get('manifest') or {},
        'items': {ident: item_to_catalogue(record)
                  for ident, record in (raw.get('items') or {}).items()},
        'professions': raw.get('professions') or {},
        'tiers': raw.get('tiers') or {},
        'categories': raw.get('categories') or {},
        'recipes': [recipe_to_catalogue(recipe) for recipe in recipes],
    }
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    target = output / 'recipes.json'
    temp = target.with_name(target.name + '.new')
    with temp.open('w', encoding='utf-8') as handle:
        json.dump(catalogue, handle, ensure_ascii=False, separators=(',', ':'))
        handle.write('\n')
    temp.replace(target)
    write_edges(catalogue, output)
    return catalogue


def write_edges(catalogue, output):
    """`result` and `ingredient` edges, both evidenced by the recipe export."""
    rows = []
    for recipe in catalogue['recipes']:
        source = {'type': 'recipe', 'id': recipe['id']}
        for key, field in (('result', 'r'), ('critical_result', 'cr')):
            result = recipe.get(key)
            if not result:
                continue
            rows.append({'from': source,
                         'to': {'type': 'item', 'id': result[0]},
                         'kind': 'result',
                         'attributes': {'quantity': result[1],
                                        'critical': key == 'critical_result'},
                         'source': field})
        for ingredient in recipe['ingredients']:
            rows.append({'from': source,
                         'to': {'type': 'item', 'id': ingredient['item_id']},
                         'kind': 'ingredient',
                         'attributes': {'quantity': ingredient['quantity'],
                                        'optional': False},
                         'source': 'i'})
        for ingredient in recipe.get('optional_ingredients') or []:
            attributes = {'quantity': ingredient['quantity'], 'optional': True}
            if 'chance' in ingredient:
                attributes['chance'] = ingredient['chance']
            rows.append({'from': source,
                         'to': {'type': 'item', 'id': ingredient['item_id']},
                         'kind': 'ingredient',
                         'attributes': attributes,
                         'source': 'o'})
    target = Path(output) / 'recipe-edges.json'
    temp = target.with_name(target.name + '.new')
    with temp.open('w', encoding='utf-8') as handle:
        json.dump({'schema': SCHEMA, 'generator_version': __version__, 'kind': 'recipe-edges', 'count': len(rows),
                   'vocabulary': vocabulary(),
                   'edges': rows}, handle, ensure_ascii=False, separators=(',', ':'))
        handle.write('\n')
    temp.replace(target)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data'
                        / 'rezepte-2026-12-07/recipes.json')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / '.cache/llb-catalogue')
    args = parser.parse_args()
    catalogue = build(args.source, args.output)
    print('recipes: %d -> %s' % (catalogue['count'], args.output / 'recipes.json'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
