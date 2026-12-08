"""Stage 1 for progressions: the client's curves.

Two classes: 3918 (linear interpolation, `LinearInterpolatingProgression_Array`
of key/value points) and 1389 (array progression, a dense
`PropertyProgression_Array` starting at `Progression_MinimumIndexValue`). This
tool reads both classes from the client inventory and writes one JSON with
id -> [x, y] points.

    python3 exporters/export_progressions.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --libraries "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ../lotro-data/progressions.json
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from llb.dat.backend import read_records

HERE = Path(__file__).resolve().parents[1]  # repository root
PROGRESSION_CLASSES = (3918, 1389)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, default=None,
                        help='Unused; the reader is Python now')
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()

    ids = [parts[0].upper() for parts in
           (line.split() for line in args.inventory.read_text(encoding='utf-8').splitlines())
           if len(parts) >= 2 and int(parts[1]) in PROGRESSION_CLASSES]
    if not ids:
        raise SystemExit('inventory has no progression records')

    records, errors = read_records(args.client, ['en'], ids)
    if errors:
        raise SystemExit('DAT read failed: %s' % errors[0])
    progressions = {}
    # The two classes differ in how a level maps to a value: an array progression
    # has one value per level, a linear one interpolates between breakpoints.
    kinds = {}
    for row in records.values():
        props = row.get('properties') or {}
        points = props.get('LinearInterpolatingProgression_Array')
        if points:
            progressions[row['id']] = [
                [int(point['LinearInterpolatingProgression_Key']),
                 float(point['LinearInterpolatingProgression_Value'])]
                for point in points]
            kinds[row['id']] = 'linear'
            continue
        values = props.get('PropertyProgression_Array')
        if values:
            start = int(props.get('Progression_MinimumIndexValue') or 1)
            progressions[row['id']] = [
                [start + index, float(value)]
                for index, value in enumerate(values)]
            kinds[row['id']] = 'array'

    result = {
        'schema': 2,
        'kind': 'progressions',
        'created_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'count': len(progressions),
        'progressions': progressions,
        'kinds': kinds,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('progressions: %d -> %s' % (len(progressions), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
