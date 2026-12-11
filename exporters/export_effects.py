"""Stage 1 for effects: the effect records used by item sets and traits.

Collects every effect id that sets and traits reference in their raw dumps and
dumps the client records. More sources (items, skills) join here later.

    python3 exporters/export_effects.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --libraries "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib" \
        --sets ../lotro-data/sets-raw.jsonl \
        --traits ../lotro-data/traits-raw.json \
        --output ../lotro-data/effects-raw.json
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
import tempfile
from pathlib import Path

from llb.dat.backend import read_records

HERE = Path(__file__).resolve().parents[1]  # repository root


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
    """Read the given ids from the client; failed ones are left out."""
    records, _ = read_records(client, languages.split(','), ids)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, default=None,
                        help='Unused; the reader is Python now')
    parser.add_argument('--sets', type=Path, default=data / 'sets-raw.jsonl')
    parser.add_argument('--traits', type=Path, default=data / 'traits-raw.json')
    parser.add_argument('--output', type=Path, default=data / 'effects-raw.json')
    parser.add_argument('--languages', default='en,de,fr')
    parser.add_argument('--inventory', type=Path, default=None,
                        help='client inventory: add every class-755 effect record')
    args = parser.parse_args()
    ids = set_effect_ids(args.sets) | trait_effect_ids(args.traits)
    if args.inventory and Path(args.inventory).is_file():
        with Path(args.inventory).open(encoding='utf-8') as handle:
            for line in handle:
                parts = line.split()
                if len(parts) >= 2 and parts[1].isdigit() and int(parts[1]) == 755:
                    ids.add(int(parts[0], 16))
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
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('effects: %d -> %s' % (len(records), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
