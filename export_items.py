#!/usr/bin/env python3
"""Export every item from the client DAT, one compact record per item.

The item ids come from the client inventory (`inventory.tsv`): the classes that
carry items are derived from the item ids themselves, never guessed. Names,
descriptions and icons are read from the DAT; slot, category, armour/weapon type,
DPS, requirements and the other item metadata come from `items-meta.json`
(`export_item_meta.py` + `catalogue/item_meta.py`), the stat curves from
`progressions.json` (`export_progressions.py`) and the percentage flags from
`stats.json` (`StatsExport.java` + `catalogue/stats.py`). Only set membership
(`sets.xml`) and the localised stat labels still come from Companion's lore
directory (`--lore`).

Read-only. Writes a new directory with `items.json` and `manifest.json`.

Usage:
    python3 export_items.py --client "<LOTRO>" --libraries "<jars>" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --item-meta ../lotro-data/items-meta.json \
        --lore "<Companion>/app/data/lore" --languages de en fr \
        --output ./items-2026-11-08
"""
import argparse
import csv
import html
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
JARS = ('delta-lotro-dat-utils', 'delta-common', 'delta-json', 'slf4j-api')
CHUNK = 1500

# ItemQuality enum in the client.
QUALITY = {1: 'LEGENDARY', 2: 'RARE', 3: 'INCOMPARABLE', 4: 'UNCOMMON', 5: 'COMMON'}
# Generic suffix of random-drop names. Named items keep their own name; these
# are the "… of Vigour" variants the site hides behind "show all".
GENERIC = re.compile(r'\bof (the )?[A-Z][A-Za-z\'-]+$')


def text_map(value):
    """Localized string property -> {locale: text}, marker kept for the site."""
    if not isinstance(value, dict):
        return {}
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else None
    if texts:
        return {lang: text for lang, text in texts.items() if isinstance(text, str) and text.strip()}
    single = value.get('value')
    return {'en': single} if isinstance(single, str) and single.strip() else {}


def load_item_meta(path):
    """id -> the same attribute view that items.xml offered."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    out = {}
    for entry in data['items']:
        meta = {
            'level': entry.get('item_level'),
            'minLevel': str(entry['min_level']) if entry.get('min_level') else None,
            'maxLevel': str(entry['max_level']) if entry.get('max_level') else None,
            'icon': entry.get('icon'),
            'category': entry.get('category'),
            'slot': entry.get('slot'),
            'armourType': entry.get('armour_type'),
            'weaponType': entry.get('weapon_type'),
            'damageType': entry.get('damage_type'),
            'requiredClass': entry.get('required_class'),
            'requiredProfession': entry.get('required_profession'),
            'slots': entry.get('essence_slots'),
            'quality': entry.get('quality'),
            'scaling': 1 if entry.get('scaling') else None,
        }
        if entry.get('dps_text') is not None:
            meta['dps'] = entry['dps_text']
        if entry.get('max_damage') is not None:
            meta['maxDamage'] = str(entry['max_damage'])
        out['%08X' % entry['id']] = {key: value for key, value in meta.items()
                                     if value is not None}
    return out


def parse_sets(path, labels_dir, languages):
    """set id -> members, level, localized name and bonuses."""
    text = path.read_text(encoding='utf-8')
    names = {}
    for lang in languages:
        found = {}
        label_path = labels_dir / lang / 'itemsSets.xml'
        if label_path.is_file():
            for key, value in re.findall(r'<label key="([^"]+)" value="([^"]*)"', label_path.read_text(encoding='utf-8')):
                found[key] = value
        names[lang] = found
    sets = {}
    for raw, body in re.findall(r'<set\b([^>]*)>(.*?)</set>', text, re.S):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', raw))
        ident = attrs.get('id')
        if not ident:
            continue
        title = {}
        for lang in languages:
            value = html.unescape(names.get(lang, {}).get(ident) or attrs.get('name') or '')
            value = re.sub(r'\s*\((?:Max Level|Höchststufe|Niveau max\.?)[^)]*\)\s*$', '', value, flags=re.I)
            title[lang] = re.sub(r'\s+', ' ', value).strip()
        members = re.findall(r'<item id="(\d+)"', body)
        bonuses = []
        for block in re.findall(r'<bonus nbItems="(\d+)">(.*?)</bonus>', body, re.S):
            # The set bonus stores a stat name, not an id. Keep name and curve;
            # the builder resolves the name against the stat labels.
            bonuses.append([int(block[0]), re.findall(r'<stat name="([^"]+)" scaling="(\d+)"', block[1])])
        sets[ident] = {
            'n': title,
            'l': int(attrs['level']) if attrs.get('level', '').isdigit() else None,
            'x': int(attrs['maxLevel']) if attrs.get('maxLevel', '').isdigit() else None,
            'i': ['%08X' % (int(i) & 0xffffffff) for i in members],
            'b': bonuses,
        }
    return sets


def load_progressions(path):
    """decimal id -> [(level, value)], from the neutral progressions file."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))['progressions']
    return {str(int(ident, 16)): [(int(x), float(y)) for x, y in points]
            for ident, points in data.items()}


def progression_value(points, level):
    if not points:
        return None
    if level <= points[0][0]:
        return points[0][1]
    if level >= points[-1][0]:
        return points[-1][1]
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        if x1 <= level <= x2:
            if x2 == x1:
                return y1
            return y1 + (y2 - y1) * (level - x1) / (x2 - x1)
    return points[-1][1]


def parse_stat_labels(lore, languages):
    labels = {}
    for lang in languages:
        path = lore / 'labels' / lang / 'stats.xml'
        found = {}
        if path.is_file():
            for key, value in re.findall(r'<label key="([^"]+)" value="([^"]*)"', path.read_text(encoding='utf-8')):
                found[key] = value
        labels[lang] = found
    return labels


def load_stats(path):
    """stat id -> percent flag, from the neutral stats file."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))['stats']
    return {str(entry['id']): {'key': entry.get('legacy_key') or entry['key'],
                               'percent': bool(entry.get('percentage'))}
            for entry in data}


def reader_classpath(libraries):
    jars = []
    for stem in JARS:
        found = list(libraries.glob(stem + '-[0-9]*.jar'))
        if len(found) != 1:
            raise ValueError('Need exactly one version of %s in %s' % (stem, libraries))
        jars.append(str(found[0].resolve()))
    return os.pathsep.join(jars)


def read_chunk(client, classpath, work, ids, languages):
    path = work / 'ids.txt'
    path.write_text('\n'.join(ids) + '\n', encoding='utf-8')
    result = subprocess.run(
        ['java', '-cp', str(work) + os.pathsep + classpath, 'DatSourceReader',
         str(client), ','.join(languages), str(path)],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True)
    rows = {}
    for line in result.stdout.decode('utf-8').splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get('error'):
            continue
        rows[row['id']] = row
    return rows


def compact(row, meta, sets_by_item, progressions, stats, labels, languages):
    props = row.get('properties') or {}
    ident = row['id']
    name = text_map(props.get('Name'))
    if not name:
        return None
    description = text_map(props.get('Description'))
    if description and all(not value.strip() for value in description.values()):
        description = {}
    level = props.get('Item_Level')
    min_level = props.get('Usage_MinLevel')
    max_level = props.get('Usage_MaxLevel')
    munge_min = props.get('ItemMunging_MinMungeLevel')
    munge_max = props.get('ItemMunging_MaxMungeLevel')
    scaling = (meta or {}).get('scaling')
    scalable = bool(scaling or munge_min or munge_max)
    display_level = int((meta or {}).get('level') or level or 0)
    if min_level is None and (meta or {}).get('minLevel', '').isdigit():
        min_level = int(meta['minLevel'])
    if min_level is None and munge_min:
        min_level = int(munge_min)
    if min_level is None and display_level:
        min_level = display_level

    quality = QUALITY.get(props.get('Item_Quality'))
    if not quality:
        quality = (meta or {}).get('quality')

    icon = [
        props.get('Icon_Layer_ImageDID'),
        props.get('Icon_Layer_BackgroundDID'),
        props.get('Icon_Layer_ShadowDID'),
        props.get('Icon_Layer_UnderlayDID'),
    ]
    if not icon[0] and (meta or {}).get('icon'):
        icon[0] = int(meta['icon'].split('-')[0])

    mods = []
    if not scalable:
        for mod in props.get('Mod_Array') or []:
            if not isinstance(mod, dict):
                continue
            stat_id = mod.get('Mod_Modified')
            progression = mod.get('Mod_Progression')
            if not stat_id or not progression:
                continue
            value = progression_value(progressions.get(str(progression)), display_level)
            if value is None:
                continue
            floor = mod.get('Mod_ProgressionFloor')
            ceiling = mod.get('Mod_ProgressionCeiling')
            if isinstance(floor, (int, float)):
                value = max(value, floor)
            if isinstance(ceiling, (int, float)):
                value = min(value, ceiling)
            # Java's Math.round for non-negative item stats.
            value = int(value + 0.5) if value >= 0 else -int(-value + 0.5)
            key = str(stat_id)
            label = (labels.get('de') or {}).get(key)
            if not label:
                continue
            mods.append([int(stat_id), value])

    set_id = sets_by_item.get(ident)
    record = {
        'n': name,
        'q': quality,
        'l': display_level,
        'ml': min_level,
        'c': (meta or {}).get('category') or 'ITEM',
        's': (meta or {}).get('slot') or '',
        'at': (meta or {}).get('armourType') or '',
        'wt': (meta or {}).get('weaponType') or '',
        'dt': (meta or {}).get('damageType') or '',
        'ic': icon[0] or 0,
        'ar': props.get('Item_Armor_Value') or 0,
        'dps': round(float(meta['dps']), 4) if (meta or {}).get('dps') else 0,
        'dmg': round(float(meta['maxDamage']), 2) if (meta or {}).get('maxDamage') else 0,
        'spd': round(float(props.get('Combat_WeaponSpeed') or 0), 2),
        'b': 1 if props.get('Inventory_BindOnAcquire') else (2 if props.get('Inventory_BindOnEquip') else 0),
        'u': 1 if props.get('Inventory_Unique') else 0,
        'x': 1 if scalable else 0,
        'm': mods,
    }
    if description:
        record['d'] = description
    if set_id:
        record['set'] = set_id
    if munge_min:
        record['sm'] = int(munge_min)
    if munge_max:
        record['sx'] = int(munge_max)
    if (meta or {}).get('requiredClass'):
        record['rc'] = meta['requiredClass']
    if (meta or {}).get('requiredProfession'):
        record['rp'] = meta['requiredProfession']
    if (meta or {}).get('slots', '').isdigit():
        record['es'] = int(meta['slots'])
    if (meta or {}).get('maxLevel', '').isdigit():
        record['xl'] = int(meta['maxLevel'])
    return ident, record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--lore', type=Path, required=True)
    parser.add_argument('--item-meta', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/items-meta.json',
                        help='neutral item metadata (export_item_meta.py)')
    parser.add_argument('--progressions', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/progressions.json',
                        help='neutral progressions (export_progressions.py)')
    parser.add_argument('--stats', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/stats.json',
                        help='neutral stats (StatsExport.java + catalogue/stats.py)')
    parser.add_argument('--languages', nargs='+', default=['de', 'en', 'fr'])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--limit', type=int, help='only the first N ids (development test)')
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Output directory already exists')

    items_meta = load_item_meta(args.item_meta)
    inventory = {}
    with args.inventory.open(encoding='utf-8') as handle:
        for row in csv.reader(handle, delimiter='\t'):
            if len(row) == 2 and re.fullmatch(r'[0-9A-F]{8}', row[0]):
                inventory[row[0]] = int(row[1])
    ids = sorted(items_meta)
    if args.limit:
        ids = ids[:args.limit]
    missing = [i for i in ids if i not in inventory]
    if missing:
        raise ValueError('%d item ids missing from inventory, e.g. %s' % (len(missing), missing[:5]))

    sets = parse_sets(args.lore / 'sets.xml', args.lore / 'labels', args.languages)
    sets_by_item = {}
    for set_id, entry in sets.items():
        for item in entry['i']:
            sets_by_item[item] = set_id
    progressions = load_progressions(args.progressions)
    stats = load_stats(args.stats)
    labels = parse_stat_labels(args.lore, args.languages)

    args.output.mkdir(parents=True)
    work = Path(tempfile.mkdtemp(prefix='itemexport-'))
    classpath = reader_classpath(args.libraries)
    subprocess.run(['javac', '--release', '8', '-cp', classpath, '-d', str(work),
                    str(HERE / 'DatSourceReader.java')], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out = {}
    read = 0
    for start in range(0, len(ids), CHUNK):
        chunk = ids[start:start + CHUNK]
        rows = read_chunk(args.client, classpath, work, chunk, args.languages)
        for ident in chunk:
            row = rows.get(ident)
            if not row:
                continue
            built = compact(row, items_meta.get(ident), sets_by_item, progressions, stats, labels, args.languages)
            if built:
                out[built[0]] = built[1]
                read += 1
        print('  %d / %d' % (min(start + CHUNK, len(ids)), len(ids)), flush=True)

    payload = {
        'items': out,
        'sets': sets,
        'stats': {
            lang: {key: [value, bool(stats.get(key, {}).get('percent'))]
                   for key, value in (labels.get(lang) or {}).items()}
            for lang in args.languages
        },
        'manifest': {
            'created_utc': datetime.now(timezone.utc).isoformat(),
            'item_ids': len(ids),
            'written': len(out),
            'inventory': str(args.inventory),
            'lore': str(args.lore),
            'languages': args.languages,
        },
    }
    (args.output / 'items.json').write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (args.output / 'manifest.json').write_text(json.dumps(payload['manifest'], ensure_ascii=False, indent=2), encoding='utf-8')
    print('written: %s (%d items)' % (args.output / 'items.json', len(out)))


if __name__ == '__main__':
    main()
