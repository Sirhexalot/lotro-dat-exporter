"""Stage 1 for stats: dump the client's property metadata.

`StatsExport.java` reads the metadata list 1879048724 and writes one JSONL
record per entry (property id, key, type, percentage, names per language).

    python3 export_stats.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --libraries "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib" \
        --output ../lotro-data/stats-raw.jsonl
"""
from __future__ import annotations

import argparse
import os
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    jars = []
    for stem in ('delta-lotro-dat-utils', 'delta-common', 'delta-json', 'slf4j-api'):
        matches = list(args.libraries.glob(stem + '-[0-9]*.jar'))
        if len(matches) != 1:
            raise SystemExit('Need exactly one %s jar in %s' % (stem, args.libraries))
        jars.append(str(matches[0].resolve()))
    classpath = os.pathsep.join(jars)
    with tempfile.TemporaryDirectory(prefix='lotro-stats-') as folder:
        work = Path(folder)
        subprocess.run(['javac', '--release', '8', '-cp', classpath, '-d', str(work),
                        str(HERE / 'StatsExport.java')], check=True)
        subprocess.run(['java', '-cp', str(work) + os.pathsep + classpath,
                        'StatsExport', str(args.client), args.languages, str(args.output)],
                       check=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
