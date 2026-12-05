#!/usr/bin/env python3
"""Export quest and deed rewards from our own DAT archives.

Reads the reward tables every quest and deed points at
(`Quest_QuestTreasureDID`), then resolves the items, titles, virtues and
traits they award. Read-only: nothing is written into the client.

The DAT backend is the same Java reader as the main export
(`DatSourceReader.java`), compiled against the same four libraries. Output is
one `rewards.json` plus a manifest; it is written to a new directory and never
merged into an existing export.

Usage:
    python3 export_rewards.py --client "/path/to/LOTRO" --libraries "/path/to/jars" \
        --export ../full-dat-en-de-fr-2026-11-03 --labels "/path/to/lore/labels" \
        --languages de en fr --output ../rewards-2026-11-06

`--labels` is LOTRO Companion's `data/lore/labels` directory: the game's own
stat names, used only to name the virtues. Everything else comes from the DAT.
"""
import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
JARS = ('delta-lotro-dat-utils', 'delta-common', 'delta-json', 'slf4j-api')
ITEM_CLASSES = {795, 796, 797, 798, 799, 800, 801, 802, 803, 804, 805, 2814}
TITLE_CLASS = 1470
TRAIT_CLASSES = {1477, 1483}
EMOTE_CLASS = 1049
PLACEHOLDER = ('DNT', 'HIDING CONTENT', 'Test ', 'Test-')


def text_of(value):
    """A localized string property as {locale: text}, or {} if it is not one."""
    if not isinstance(value, dict):
        return {}
    texts = value.get('texts')
    return {k: v for k, v in texts.items() if isinstance(v, str) and v.strip()} if isinstance(texts, dict) else {}


def is_placeholder(text):
    return bool(text) and any(mark in text for mark in PLACEHOLDER)


def run_reader(client, libraries, locales, ids, work):
    """Compile DatSourceReader once and read the given IDs into JSONL."""
    jars = []
    for stem in JARS:
        matches = list(libraries.glob(stem + '-[0-9]*.jar'))
        if len(matches) != 1:
            raise ValueError('Need exactly one version of %s in %s' % (stem, libraries))
        jars.append(str(matches[0].resolve()))
    classpath = os.pathsep.join(jars)
    subprocess.run(['javac', '--release', '8', '-cp', classpath, '-d', str(work),
                    str(HERE / 'DatSourceReader.java')], check=True)
    ids_file = work / 'ids.txt'
    ids_file.write_text('\n'.join(ids) + '\n', encoding='utf-8')
    result = subprocess.run(
        ['java', '-cp', str(work) + os.pathsep + classpath, 'DatSourceReader',
         str(client), ','.join(locales), str(ids_file)],
        stdout=subprocess.PIPE, check=True)
    records = {}
    for line in result.stdout.decode('utf-8').splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if 'error' in row:
            raise ValueError('DAT read failed for %s: %s' % (row['id'], row['error']))
        records[row['id']] = row
    return records


def virtue_names(labels, languages):
    """Virtue stat id -> localized game name, from the client's stat labels."""
    names = {}
    for language in languages:
        path = labels / language / 'stats.xml'
        if not path.is_file():
            raise ValueError('Missing stat labels: %s' % path)
        import re
        pattern = re.compile(r'<label key="(\d+)" value="([^"]*)"')
        for match in pattern.finditer(path.read_text(encoding='utf-8')):
            names.setdefault(int(match.group(1)), {})[language] = match.group(2)
    return names


def export(export_dir, tables, details, virtues, languages):
    """Turn raw DAT rows into the small reward catalogue the builder reads."""
    item_out, title_out, trait_out, emote_out = {}, {}, {}, {}
    for ident, row in details.items():
        props = row.get('properties') or {}
        cls = row.get('class_index')
        if cls in ITEM_CLASSES:
            name = text_of(props.get('Name'))
            if not name or is_placeholder(name.get('en')):
                continue
            entry = {'n': {lang: name[lang] for lang in languages if name.get(lang)}}
            for key, target in (('Item_Quality', 'q'), ('Item_Level', 'l'),
                                ('Inventory_BindOnAcquire', 'b'), ('Item_Armor_Value', 'ar'),
                                ('Item_Value', 'val')):
                value = props.get(key)
                if isinstance(value, int) and value:
                    entry[target] = value
            # Weapons carry damage numbers; float, so they are read separately.
            for key, target in (('Combat_BaseDPS', 'dps'), ('Combat_Damage', 'dmg'),
                                ('Combat_WeaponSpeed', 'spd')):
                value = props.get(key)
                if isinstance(value, (int, float)) and value:
                    entry[target] = round(float(value), 2)
            description = text_of(props.get('Description'))
            description = {lang: text.strip() for lang, text in description.items() if text.strip()}
            if description and any(description.values()):
                entry['d'] = description
            item_out[ident] = entry
        elif cls == TITLE_CLASS:
            name = text_of(props.get('Title_String'))
            if name and not is_placeholder(name.get('en')):
                title_out[ident] = {'n': {lang: name[lang] for lang in languages if name.get(lang)}}
        elif cls in TRAIT_CLASSES:
            name = text_of(props.get('Trait_Name'))
            if name and not is_placeholder(name.get('en')):
                trait_out[ident] = {'n': {lang: name[lang] for lang in languages if name.get(lang)}}
        elif cls == EMOTE_CLASS:
            name = text_of(props.get('Emote_Description')) or text_of(props.get('Name'))
            command = props.get('Emote_CommandString')
            if not name and isinstance(command, str) and command.strip():
                name = {language: '/%s' % command.strip().lstrip('/') for language in languages}
            if name and not is_placeholder(name.get('en')):
                emote_out[ident] = {'n': {lang: name[lang] for lang in languages if name.get(lang)}}

    table_out = {}
    for ident, row in tables.items():
        props = row.get('properties') or {}
        table = {}
        fixed = [['%08X' % e['QuestTreasure_Item'], e.get('QuestTreasure_ItemQuantity', 1)]
                 for e in props.get('QuestTreasure_FixedItemArray') or []
                 if isinstance(e, dict) and e.get('QuestTreasure_Item')]
        choice = [['%08X' % e['QuestTreasure_Item'], e.get('QuestTreasure_ItemQuantity', 1)]
                  for e in props.get('QuestTreasure_SelectableItemArray') or []
                  if isinstance(e, dict) and e.get('QuestTreasure_Item')]
        titles = ['%08X' % (v & 0xffffffff)
                  for v in props.get('QuestTreasure_FixedTitleArray') or []]
        titles += ['%08X' % (v & 0xffffffff)
                   for v in props.get('QuestTreasure_SelectableTitleArray') or []]
        feelings = [[v & 0xffffffff, 1] for v in props.get('QuestTreasure_FixedEmoteArray') or []]
        feelings += [[v & 0xffffffff, 1] for v in props.get('QuestTreasure_SelectableEmoteArray') or []]
        traits = ['%08X' % (v & 0xffffffff) for v in props.get('QuestTreasure_FixedTraitArray') or []]
        fixed_virtues = [[e['QuestTreasure_Virtue'], e.get('QuestTreasure_Virtue_Increment', 1)]
                         for e in props.get('QuestTreasure_FixedVirtueArray') or []
                         if isinstance(e, dict) and e.get('QuestTreasure_Virtue') in virtues]
        if fixed:
            table['fixed'] = [e for e in fixed if e[0] in item_out]
        if choice:
            table['choice'] = [e for e in choice if e[0] in item_out]
        if titles:
            table['titles'] = [t for t in titles if t in title_out]
        if fixed_virtues:
            table['virtues'] = fixed_virtues
        if traits:
            table['traits'] = [t for t in traits if t in trait_out]
        if feelings:
            table['emotes'] = [e[0] for e in feelings if '%08X' % e[0] in emote_out]
        if table:
            table_out[ident] = table

    virtue_out = {}
    for ident, entry in virtues.items():
        name = entry.get('n') if 'n' in entry else {lang: entry.get(lang) for lang in languages if entry.get(lang)}
        if name and not is_placeholder(name.get('en') or ''):
            virtue_out[str(ident)] = {'n': name}

    return {'tables': table_out, 'items': item_out, 'titles': title_out,
            'virtues': virtue_out, 'traits': trait_out, 'emotes': emote_out}


def main():
    parser = argparse.ArgumentParser(description='Export quest and deed rewards from the client DAT.')
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, required=True)
    parser.add_argument('--export', type=Path, required=True)
    parser.add_argument('--labels', type=Path, required=True)
    parser.add_argument('--languages', nargs='+', choices=['de', 'en', 'fr'], default=['de'])
    parser.add_argument('--output', type=Path, required=True, help='Must not exist')
    args = parser.parse_args()

    if args.output.exists():
        raise ValueError('Output directory already exists')
    languages = list(dict.fromkeys(args.languages))
    quests = json.loads((args.export / 'quests.json').read_text(encoding='utf-8'))
    deeds = json.loads((args.export / 'deeds.json').read_text(encoding='utf-8'))

    treasure_ids = {}
    for record in quests + deeds:
        value = (record.get('properties') or {}).get('Quest_QuestTreasureDID')
        if value:
            treasure_ids['%08X' % value] = True
    if len(treasure_ids) < 1000:
        raise ValueError('Implausibly few reward tables; refusing')

    with tempfile.TemporaryDirectory(prefix='lotro-rewards-') as tmp:
        work = Path(tmp)
        tables = run_reader(args.client, args.libraries, languages, sorted(treasure_ids), work)
        referenced = set()
        for row in tables.values():
            props = row.get('properties') or {}
            for key in ('QuestTreasure_FixedItemArray', 'QuestTreasure_SelectableItemArray'):
                referenced.update('%08X' % e['QuestTreasure_Item'] for e in props.get(key) or []
                                  if isinstance(e, dict) and e.get('QuestTreasure_Item'))
            for key in ('QuestTreasure_FixedTitleArray', 'QuestTreasure_SelectableTitleArray',
                        'QuestTreasure_FixedTraitArray', 'QuestTreasure_FixedEmoteArray',
                        'QuestTreasure_SelectableEmoteArray'):
                referenced.update('%08X' % (v & 0xffffffff) for v in props.get(key) or [])
        details = run_reader(args.client, args.libraries, languages, sorted(referenced), work)

    labels = virtue_names(args.labels, languages)
    virtue_rows = {}
    for row in tables.values():
        props = row.get('properties') or {}
        for entry in props.get('QuestTreasure_FixedVirtueArray') or []:
            if isinstance(entry, dict) and entry.get('QuestTreasure_Virtue') in labels:
                virtue_rows[entry['QuestTreasure_Virtue']] = labels[entry['QuestTreasure_Virtue']]

    data = export(args.export, tables, details, virtue_rows, languages)
    data['manifest'] = {
        'schema': 1,
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'export': str(args.export.name),
        'languages': languages,
        'reward_tables': len(data['tables']),
        'items': len(data['items']),
        'titles': len(data['titles']),
        'virtues': len(data['virtues']),
        'traits': len(data['traits']),
        'emotes': len(data['emotes']),
        'virtue_names_source': 'client stat labels via LOTRO Companion lore labels',
        'backend': 'java-dat-utils DatSourceReader',
        'source_archives': [{'file': p.name, 'size': p.stat().st_size}
                            for p in sorted(args.client.glob('client_*.dat'))],
    }
    args.output.mkdir(parents=False)
    text = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    (args.output / 'rewards.json').write_text(text, encoding='utf-8')
    print(json.dumps(data['manifest'], ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
