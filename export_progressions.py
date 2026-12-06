"""Stage 1 for progressions: the client's curves.

Two classes: 3918 (linear interpolation, `LinearInterpolatingProgression_Array`
of key/value points) and 1389 (array progression, a dense
`PropertyProgression_Array` starting at `Progression_MinimumIndexValue`). This
tool reads both classes from the client inventory and writes one JSON with
id -> [x, y] points.

    python3 export_progressions.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --libraries "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ../lotro-data/progressions.json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROGRESSION_CLASSES = (3918, 1389)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()

    ids = [parts[0].upper() for parts in
           (line.split() for line in args.inventory.read_text(encoding='utf-8').splitlines())
           if len(parts) >= 2 and int(parts[1]) in PROGRESSION_CLASSES]
    if not ids:
        raise SystemExit('inventory has no progression records')

    jars = []
    for stem in ('delta-lotro-dat-utils', 'delta-common', 'delta-json', 'slf4j-api'):
        matches = list(args.libraries.glob(stem + '-[0-9]*.jar'))
        if len(matches) != 1:
            raise SystemExit('Need exactly one %s jar in %s' % (stem, args.libraries))
        jars.append(str(matches[0].resolve()))
    classpath = os.pathsep.join(jars)
    with tempfile.TemporaryDirectory(prefix='lotro-progressions-') as folder:
        work = Path(folder)
        (work / 'ids.txt').write_text('\n'.join(ids), encoding='utf-8')
        subprocess.run(['javac', '--release', '8', '-cp', classpath, '-d', str(work),
                        str(HERE / 'DatSourceReader.java')], check=True)
        with (work / 'raw.jsonl').open('wb') as out:
            subprocess.run(['java', '-cp', str(work) + os.pathsep + classpath,
                            'DatSourceReader', str(args.client), 'en', str(work / 'ids.txt')],
                           stdout=out, check=True)
        progressions = {}
        for line in (work / 'raw.jsonl').read_text(encoding='utf-8').splitlines():
            row = json.loads(line)
            props = row.get('properties') or {}
            points = props.get('LinearInterpolatingProgression_Array')
            if points:
                progressions[row['id']] = [
                    [int(point['LinearInterpolatingProgression_Key']),
                     float(point['LinearInterpolatingProgression_Value'])]
                    for point in points]
                continue
            values = props.get('PropertyProgression_Array')
            if values:
                start = int(props.get('Progression_MinimumIndexValue') or 1)
                progressions[row['id']] = [
                    [start + index, float(value)]
                    for index, value in enumerate(values)]

    result = {
        'schema': 1,
        'kind': 'progressions',
        'created_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'count': len(progressions),
        'progressions': progressions,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    temp.replace(args.output)
    print('progressions: %d -> %s' % (len(progressions), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
