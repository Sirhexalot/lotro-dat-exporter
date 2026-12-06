"""Stage 1 for traits and trait trees: the client records.

Trait ids come from the client inventory (classes 1477, 1478, 1483, 1494, 2525,
3438, 3509). The trait control record 0x7000025B lists the point-based trait
trees per class nature; each tree is a class 3486 record.

    python3 export_traits.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --libraries "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ../lotro-data/traits-raw.json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRAIT_CLASSES = (1477, 1478, 1483, 1494, 2525, 3438, 3509)
CONTROL_ID = '7000025B'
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
    records = {}
    for line in out.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if 'error' in row:
            raise SystemExit('DAT read failed: %s' % row)
        records[row['id']] = row
    return records


def dump_property_names(ids, client, libraries, work):
    cp = classpath(libraries)
    subprocess.run(['javac', '--release', '8', '-cp', cp, '-d', str(work),
                    str(HERE / 'PropertyNamesExport.java')], check=True)
    (work / 'property-ids.txt').write_text('\n'.join(ids) + '\n', encoding='utf-8')
    out = work / 'property-names.jsonl'
    subprocess.run(['java', '-cp', str(work) + os.pathsep + cp,
                    'PropertyNamesExport', str(client), str(work / 'property-ids.txt'),
                    str(out)], check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    names = {}
    for line in out.read_text(encoding='utf-8').splitlines():
        if line.strip():
            row = json.loads(line)
            names[str(row['id'])] = row['name']
    return names


def dump_virtues(client, libraries, work):
    cp = classpath(libraries)
    subprocess.run(['javac', '--release', '8', '-cp', cp, '-d', str(work),
                    str(HERE / 'TraitVirtuesExport.java')], check=True)
    out = work / 'virtues.json'
    subprocess.run(['java', '-cp', str(work) + os.pathsep + cp, 'TraitVirtuesExport',
                    str(client), str(out)], check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    return json.loads(out.read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()

    ids = []
    with args.inventory.open(encoding='utf-8') as handle:
        for line in handle:
            parts = line.split()
            if len(parts) >= 2 and int(parts[1]) in TRAIT_CLASSES:
                ids.append(parts[0].upper())
    ids.sort()
    if not ids:
        raise SystemExit('no trait ids in %s' % args.inventory)

    with tempfile.TemporaryDirectory(prefix='lotro-traits-') as folder:
        work = Path(folder)
        traits = dump(ids, args.client, args.libraries, args.languages, work, 'traits')
        property_ids = sorted({str(row['properties']['Trait_Virtue_Rank_PropertyName'])
                               for row in traits.values()
                               if row.get('properties', {}).get('Trait_Virtue_Rank_PropertyName')})
        property_names = dump_property_names(property_ids, args.client, args.libraries, work)
        virtues = dump_virtues(args.client, args.libraries, work)
        control = dump([CONTROL_ID], args.client, args.libraries, args.languages,
                       work, 'control')[CONTROL_ID]
        tree_ids = []
        natures = {}
        for entry in control['properties']['Trait_Control_PointBasedTraitNature_Array']:
            nature = entry['Trait_Control_TraitNature_Key']
            natures[str(nature)] = ['%08X' % int(value)
                                    for value in entry['Trait_Control_PointBasedTrait_TraitTreeArray']]
            tree_ids.extend(natures[str(nature)])
        trees = dump(tree_ids, args.client, args.libraries, args.languages, work, 'trees')
        progression_ids = []
        for row in trees.values():
            props = row.get('properties') or {}
            for entry in props.get('Trait_TraitTree_SpecializationsArray') or []:
                value = entry.get('Trait_TraitTree_SpecializationProgression')
                if value:
                    progression_ids.append('%08X' % int(value))
        progressions = dump(sorted(set(progression_ids)), args.client, args.libraries,
                            args.languages, work, 'progressions')

    by_class = {}
    for row in traits.values():
        by_class[str(row.get('class_index'))] = by_class.get(str(row.get('class_index')), 0) + 1
    result = {
        'schema': 1,
        'kind': 'traits-raw',
        'traits': traits,
        'control': control,
        'natures': natures,
        'trees': trees,
        'progressions': progressions,
        'property_names': property_names,
        'virtues': virtues,
        'counts': {'traits': len(traits), 'trees': len(trees),
                   'progressions': len(progressions), 'by_class': by_class},
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    temp.replace(args.output)
    print(json.dumps(result['counts'], ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
