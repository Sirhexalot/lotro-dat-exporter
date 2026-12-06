"""Stage 1 for item metadata: every item record from the client.

The ids come from the client inventory, restricted to the classes the item
loader handles (see `TRAIT`/`ITEM_CLASSES`). One JSON record per item, full
property set, so later stages can add fields without another DAT run.

    python3 export_item_meta.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --libraries "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ../lotro-data/items-raw.jsonl
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ITEM_CLASSES = (794, 795, 796, 797, 798, 799, 802, 803, 804, 805, 815, 1722,
                2097, 2814, 3663, 3924, 4178)
RECIPE_CLASS = 1024
JARS = ('delta-lotro-dat-utils', 'delta-common', 'delta-json', 'slf4j-api')


def classpath(libraries):
    jars = []
    for stem in JARS:
        matches = list(Path(libraries).glob(stem + '-[0-9]*.jar'))
        if len(matches) != 1:
            raise SystemExit('Need exactly one %s jar in %s' % (stem, libraries))
        jars.append(str(matches[0].resolve()))
    return os.pathsep.join(jars)


def dump(ids, client, libraries, languages, work, name):
    (work / (name + '-ids.txt')).write_text('\n'.join(ids) + '\n', encoding='utf-8')
    cp = classpath(libraries)
    subprocess.run(['javac', '--release', '8', '-cp', cp, '-d', str(work),
                    str(HERE / 'DatSourceReader.java')], check=True)
    out = work / (name + '.jsonl')
    with out.open('wb') as handle:
        subprocess.run(['java', '-cp', str(work) + os.pathsep + cp,
                        'DatSourceReader', str(client), languages,
                        str(work / (name + '-ids.txt'))],
                       stdout=handle, stderr=subprocess.DEVNULL, check=True)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    parser.add_argument('--tables-output', type=Path,
                        help='write the referenced DPS tables next to the items')
    parser.add_argument('--field-icons', type=Path,
                        help='write the field icons that recipes give to items')
    parser.add_argument('--limit', type=int, help='only the first N ids')
    args = parser.parse_args()

    ids = []
    recipe_ids = []
    with args.inventory.open(encoding='utf-8') as handle:
        for line in handle:
            parts = line.split()
            if len(parts) < 2:
                continue
            class_index = int(parts[1])
            if class_index in ITEM_CLASSES:
                ids.append(parts[0].upper())
            elif class_index == RECIPE_CLASS and args.field_icons:
                recipe_ids.append(parts[0].upper())
    ids.sort()
    recipe_ids.sort()
    if args.limit:
        step = max(1, len(ids) // args.limit)
        ids = ids[::step][:args.limit]
    if not ids:
        raise SystemExit('no item ids in %s' % args.inventory)

    with tempfile.TemporaryDirectory(prefix='lotro-items-') as folder:
        work = Path(folder)
        source = dump(ids, args.client, args.libraries, args.languages, work, 'items')
        if args.tables_output:
            table_ids = sorted({('%08X' % int(record['properties']['Combat_DPS_LUT']))
                                for record in (json.loads(line) for line in
                                               source.read_text(encoding='utf-8').splitlines()
                                               if line.strip())
                                if record.get('properties', {}).get('Combat_DPS_LUT')})
            table_file = dump(table_ids, args.client, args.libraries, args.languages,
                              work, 'dps')
            tables = {}
            for line in table_file.read_text(encoding='utf-8').splitlines():
                if line.strip():
                    record = json.loads(line)
                    tables[record['id']] = record
            args.tables_output.parent.mkdir(parents=True, exist_ok=True)
            args.tables_output.write_text(
                json.dumps({'schema': 1, 'kind': 'dps-tables', 'tables': tables},
                           ensure_ascii=False, separators=(',', ':')),
                encoding='utf-8')
            print('dps tables: %d' % len(tables))
        if args.field_icons:
            recipes = dump(recipe_ids, args.client, args.libraries, args.languages,
                           work, 'recipes')
            icons = {}
            for record in (json.loads(line) for line in
                           recipes.read_text(encoding='utf-8').splitlines() if line.strip()):
                props = record.get('properties') or {}
                pairs = [(props.get('CraftRecipe_ResultItem'),
                          props.get('CraftRecipe_Field_ResultIcon')),
                         (props.get('CraftRecipe_CriticalResultItem'),
                          props.get('CraftRecipe_Field_CritResultIcon'))]
                for output in props.get('CraftRecipe_MultiOutputArray') or []:
                    pairs.append((output.get('CraftRecipe_ResultItem'),
                                  props.get('CraftRecipe_Field_ResultIcon')))
                    pairs.append((output.get('CraftRecipe_CriticalResultItem'),
                                  props.get('CraftRecipe_Field_CritResultIcon')))
                for item, icon in pairs:
                    if item and icon:
                        icons.setdefault('%08X' % int(item), int(icon))
            args.field_icons.parent.mkdir(parents=True, exist_ok=True)
            args.field_icons.write_text(
                json.dumps({'schema': 1, 'kind': 'field-icons', 'icons': icons},
                           ensure_ascii=False, separators=(',', ':')),
                encoding='utf-8')
            print('field icons: %d' % len(icons))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        temp = args.output.with_name(args.output.name + '.new')
        with source.open('rb') as reader, temp.open('wb') as writer:
            for line in reader:
                if not line.strip():
                    continue
                row = json.loads(line)
                if 'error' in row:
                    raise SystemExit('DAT read failed: %s' % row)
                writer.write(json.dumps(row, ensure_ascii=False,
                                        separators=(',', ':')).encode('utf-8'))
                writer.write(b'\n')
        temp.replace(args.output)
    size = args.output.stat().st_size
    print('%d items -> %s (%.1f MB)' % (len(ids), args.output, size / 1048576.0))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
