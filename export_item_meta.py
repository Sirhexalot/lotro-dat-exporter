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
    parser.add_argument('--limit', type=int, help='only the first N ids')
    args = parser.parse_args()

    ids = []
    with args.inventory.open(encoding='utf-8') as handle:
        for line in handle:
            parts = line.split()
            if len(parts) >= 2 and int(parts[1]) in ITEM_CLASSES:
                ids.append(parts[0].upper())
    ids.sort()
    if args.limit:
        step = max(1, len(ids) // args.limit)
        ids = ids[::step][:args.limit]
    if not ids:
        raise SystemExit('no item ids in %s' % args.inventory)

    with tempfile.TemporaryDirectory(prefix='lotro-items-') as folder:
        work = Path(folder)
        source = dump(ids, args.client, args.libraries, args.languages, work, 'items')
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
