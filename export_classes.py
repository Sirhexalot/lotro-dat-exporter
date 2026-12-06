"""Stage 1 for class definitions: the class directory and its records.

The directory is properties at 0x7900020E (read as 7000020E, the reader adds
the properties offset); `AdvTable_LevelTableList` holds the 12 class ids.

    python3 export_classes.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --libraries "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib" \
        --output ../lotro-data/classes-raw.json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIRECTORY_ID = '7000020E'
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


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='lotro-classes-') as folder:
        work = Path(folder)
        directory = dump([DIRECTORY_ID], args.client, args.libraries,
                         args.languages, work, 'directory')[DIRECTORY_ID]
        ids = ['%08X' % int(value)
               for value in directory['properties']['AdvTable_LevelTableList']]
        classes = dump(ids, args.client, args.libraries, args.languages, work, 'classes')
    result = {'schema': 1, 'kind': 'classes-raw', 'directory': directory,
              'classes': classes, 'count': len(classes)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    temp.replace(args.output)
    print('classes: %d -> %s' % (len(classes), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
