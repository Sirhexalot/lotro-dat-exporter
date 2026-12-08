#!/usr/bin/env python3
"""Website hand-off: item detail records keyed by item ID.

This is deliberately **not** a navigation list. The central catalogue index
already owns the item list; this file only enriches IDs with names, stats,
icons, sets, recipes and source references. Join by the eight-digit item ID.

Reads the full export (`items-<date>/items.json`), the recipe export, the
vendor sell lists and the published reward source index. Writes one JSON:

    daten/gegenstand-details.json

Usage:
    python3 exporters/export_item_details.py --output ../../lotro-log-book/daten/gegenstand-details.json
"""
import argparse
import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]  # repository root
JEWELLERY = {'EAR', 'NECK', 'WRIST', 'FINGER', 'POCKET', 'LEFT_EAR', 'RIGHT_EAR',
             'LEFT_WRIST', 'RIGHT_WRIST', 'LEFT_FINGER', 'RIGHT_FINGER'}


def sauber(text):
    text = html.unescape(text or '')
    text = text.replace('\\q', '"').replace('\\n', ' ')
    text = re.sub(r'\$\{[A-Z_]+:([^}]*)\}',
                  lambda m: re.sub(r'\[[A-Za-z]{1,4}\]', '', m.group(1).split('|')[0]).strip(), text)
    text = re.sub(r'\[[A-Za-z/]{1,8}\]', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def js_json(path, marker):
    text = path.read_text(encoding='utf-8')
    match = re.search(r'window\.' + re.escape(marker) + r'\s*=\s*', text)
    if not match:
        return None
    return json.JSONDecoder().raw_decode(text[match.end():])[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--items', type=Path, required=True, help='items.json of an export_items.py run')
    parser.add_argument('--recipes', type=Path, required=True, help='recipes.json of an export_recipes.py run')
    parser.add_argument('--vendors', type=Path, required=True, help='vendor-items.json of an export_vendor_items.py run')
    parser.add_argument('--rewards', type=Path, default=HERE.parent / 'lotro-log-book/web/belohnungen-de.js')
    parser.add_argument('--ids', type=Path, help='only these item IDs, one per line (e.g. the central G index)')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()

    data = json.loads(args.items.read_text(encoding='utf-8'))
    items = data['items']
    recipes = json.loads(args.recipes.read_text(encoding='utf-8'))
    result_to_recipe = {}
    for recipe in recipes.get('recipes') or []:
        result = recipe.get('r') or []
        if result:
            result_to_recipe.setdefault(result[0], recipe['id'])
    vendors = json.loads(args.vendors.read_text(encoding='utf-8')) if args.vendors.is_file() else {'items': {}}

    reward_sources = {}
    published = js_json(args.rewards, 'MQL_BELOHNUNGEN') if args.rewards.is_file() else None
    for row in (published or {}).get('g') or []:
        sources = []
        for source in row[5] or []:
            if source and source[0] in ('q', 'd') and source[1]:
                sources.append({'type': source[0], 'id': str(source[1])})
        if sources:
            reward_sources[str(row[0])] = sources

    def is_equipment(item):
        return item['c'] in ('ARMOUR', 'WEAPON') or (item['c'] == 'ITEM' and item['s'] in JEWELLERY)

    def kind(item):
        if item['c'] == 'WEAPON':
            return 'w'
        if item['c'] == 'ARMOUR':
            return 'a'
        return 'j'

    allowed = None
    if args.ids:
        allowed = {line.strip().upper() for line in args.ids.read_text(encoding='utf-8').splitlines() if line.strip()}
    out = {}
    for ident, item in items.items():
        if not is_equipment(item):
            continue
        if allowed is not None and ident not in allowed:
            continue
        entry = {
            'name': {lang: sauber(value) for lang, value in item['n'].items()},
            'quality': item['q'],
            'level': item['l'],
            'minLevel': item['ml'],
            'category': item['c'],
            'kind': kind(item),
            'slot': item['s'],
            'subtype': item['at'] or item['wt'],
            'icon': item['ic'],
            'armour': item['ar'],
            'dps': item['dps'],
            'damage': item['dmg'],
            'speed': item['spd'],
            'damageType': item['dt'],
            'binding': item['b'],
            'unique': bool(item['u']),
            'essenceSlots': item.get('es', 0),
            'scalable': bool(item['x']),
            'stats': item['m'],
        }
        if item.get('d'):
            entry['description'] = {lang: sauber(value) for lang, value in item['d'].items()}
        if item.get('set'):
            entry['set'] = item['set']
        if item.get('rc'):
            entry['requiredClass'] = item['rc']
        if item.get('rp'):
            entry['requiredProfession'] = item['rp']
        if item.get('sm') or item.get('sx'):
            entry['scale'] = [item.get('sm'), item.get('sx')]
        if ident in result_to_recipe:
            entry['recipe'] = result_to_recipe[ident]
        if ident in reward_sources:
            entry['sources'] = reward_sources[ident]
        if ident in vendors.get('items', {}):
            entry['vendors'] = vendors['items'][ident]
        out[ident] = entry

    payload = {
        'schema': 1,
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'source': 'Client-DAT via export_items.py, 2026-11-08',
        'note': 'Lookup by item ID. Use only IDs that already exist in the central G index; this file is not a second item list.',
        'items': out,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8', newline='\n')
    print('written: %s (%d items, %.1f MB)' % (args.output, len(out), args.output.stat().st_size / 1048576))


if __name__ == '__main__':
    main()
