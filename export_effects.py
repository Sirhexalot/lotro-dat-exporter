"""Stage 1 for effects: the effect records used by item sets and traits.

Collects every effect id that sets and traits reference in their raw dumps and
dumps the client records. More sources (items, skills) join here later.

    python3 export_effects.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --libraries "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib" \
        --sets ../lotro-data/sets-raw.jsonl \
        --traits ../lotro-data/traits-raw.json \
        --output ../lotro-data/effects-raw.json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
JARS = ('delta-lotro-dat-utils', 'delta-common', 'delta-json', 'slf4j-api')


def classpath(libraries):
    jars = []
    for stem in JARS:
        matches = list(Path(libraries).glob(stem + '-[0-9]*.jar'))
        if len(matches) != 1:
            raise SystemExit('Need exactly one %s jar in %s' % (stem, libraries))
        jars.append(str(matches[0].resolve()))
    return os.pathsep.join(jars)


def set_effect_ids(path):
    ids = set()
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    for row in data['sets'].values():
        for bonus in (row.get('properties') or {}).get('Set_ActiveCountDataList') or []:
            for effect in bonus.get('Set_EffectDataList') or []:
                value = effect.get('EffectGenerator_EffectID')
                if value:
                    ids.add(int(value))
    return ids


def trait_effect_ids(path):
    ids = set()
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    for row in data['traits'].values():
        props = row.get('properties') or {}
        for key in ('EffectGenerator_TraitEffectList',
                    'EffectGenerator_Virtue_PassiveEffectList'):
            for effect in props.get(key) or []:
                value = effect.get('EffectGenerator_EffectID')
                if value:
                    ids.add(int(value))
        for key in ('Trait_EffectSkill_AtRankEffects_Array',):
            for group in props.get(key) or []:
                for value in group.get('Trait_EffectSkill_Effect_Array') or []:
                    if value:
                        ids.add(int(value))
    return ids


def dump(ids, client, libraries, languages, work):
    (work / 'ids.txt').write_text('\n'.join(ids) + '\n', encoding='utf-8')
    cp = classpath(libraries)
    subprocess.run(['javac', '--release', '8', '-cp', cp, '-d', str(work),
                    str(HERE / 'DatSourceReader.java')], check=True)
    out = work / 'effects.jsonl'
    with out.open('wb') as handle:
        subprocess.run(['java', '-cp', str(work) + os.pathsep + cp,
                        'DatSourceReader', str(client), languages,
                        str(work / 'ids.txt')],
                       stdout=handle, stderr=subprocess.DEVNULL, check=True)
    records = {}
    for line in out.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if 'error' in row:
            continue
        records[row['id']] = row
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, required=True)
    parser.add_argument('--sets', type=Path, default=data / 'sets-raw.jsonl')
    parser.add_argument('--traits', type=Path, default=data / 'traits-raw.json')
    parser.add_argument('--output', type=Path, default=data / 'effects-raw.json')
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()
    ids = set_effect_ids(args.sets) | trait_effect_ids(args.traits)
    if not ids:
        raise SystemExit('no effect ids found')
    id_strings = ['%08X' % value for value in sorted(ids)]
    with tempfile.TemporaryDirectory(prefix='lotro-effects-') as folder:
        records = dump(id_strings, args.client, args.libraries, args.languages,
                       Path(folder))
    result = {'schema': 1, 'kind': 'effects-raw', 'count': len(records),
              'effects': records}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    temp.replace(args.output)
    print('effects: %d -> %s' % (len(records), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
