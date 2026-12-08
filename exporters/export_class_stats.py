"""Character class stat contributions from the client's class records.

Each class record carries `AdvTable_DerivedStat_Configuration`: for every derived
stat (physical mastery, evade, mitigation, …) a list of source stats with their
factor. LOTRO Companion writes the same pairs to `statContribs.xml`; this export
keeps them neutral, so the advisor's "main stat" of a class can be derived
without the lore file.

The source and target codes are stat-type numbers from the client's
`DerivedStatType` enum, mapped to the symbolic keys the loot and the character
import use. Codes the client only labels as comments (3–5, 19–23, …) and
war-steed sources are dropped, as Companion drops them. Companion's implicit
pairs (armour → mitigation, tactical mastery → outgoing healing) are not client
data and stay out; no consumer of this file needs them.

    python3 exporters/export_class_stats.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --classes ../lotro-data/classes.json \
        --output ../lotro-data/class-stats.json
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import DatSource
from llb.dat.properties import DBPROPERTIES_OFFSET

# DerivedStatType (client enum 587203378), named as Companion names them.
SOURCES = {1: 'VITALITY', 2: 'AGILITY', 3: 'FATE', 4: 'MIGHT', 5: 'WILL'}
TARGETS = {1: 'MORALE', 2: 'POWER', 6: 'OUTGOING_HEALING', 7: 'CRITICAL_RATING',
           8: 'PHYSICAL_MITIGATION', 9: 'TACTICAL_MITIGATION', 10: 'BLOCK',
           11: 'PARRY', 12: 'EVADE', 13: 'RESISTANCE', 14: 'ICMR', 15: 'OCMR',
           16: 'ICPR', 17: 'OCPR', 18: 'FINESSE', 26: 'TACTICAL_MASTERY',
           27: 'PHYSICAL_MASTERY'}


def value_of(prop):
    return prop.value if prop is not None else None


def class_record(source, ident: int):
    data = source.archive.read(ident + DBPROPERTIES_OFFSET)
    if data is None:
        return None
    return source.decoder.decode(data)


def contributions(props) -> list[list]:
    """[[source key, target key, factor], …] in record order, mapped pairs only."""
    out = []
    configuration = props.get('AdvTable_DerivedStat_Configuration')
    if configuration is None:
        return out
    for derived in configuration.value:
        target = TARGETS.get(value_of(derived.get('AdvTable_DerivedStat')))
        if not target:
            continue
        formulas = derived.get('AdvTable_DerivedStat_Formula_StatList')
        if formulas is None:
            continue
        for formula in formulas.value:
            source_key = SOURCES.get(value_of(
                formula.get('AdvTable_DerivedStat_Formula_Stat')))
            factor = value_of(formula.get('AdvTable_DerivedStat_Formula_Value'))
            if not source_key or not factor:
                continue
            out.append([source_key, target, factor])
    return out


def build(client: Path, classes_path: Path) -> dict:
    classes = json.loads(classes_path.read_text(encoding='utf-8'))['classes']
    result = {}
    with DatSource(client, ['en']) as source:
        for entry in classes:
            props = class_record(source, entry['id'])
            if props is None:
                raise SystemExit('class record missing: %s' % entry['key'])
            result[entry['key']] = {
                'code': entry.get('code'),
                'contributions': contributions(props),
            }
    return {'schema': 1, 'kind': 'class-stats', 'count': len(result),
            'classes': result}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    root = Path.home() / 'Developer' / 'Lotro' / 'lotro-data'
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--classes', type=Path, default=root / 'classes.json')
    parser.add_argument('--output', type=Path, default=root / 'class-stats.json')
    args = parser.parse_args()
    result = build(args.client, args.classes)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('class stats: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
