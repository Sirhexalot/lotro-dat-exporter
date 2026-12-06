"""Stage 1 for item sets: the set directory and every set record from the DAT.

The directory record is properties at 0x79009869 (the record id itself, passed
as 0x70009869 because DatSourceReader adds the properties offset); the set
definitions are class 1824 records.

    python3 export_item_sets.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --libraries "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib" \
        --output ../lotro-data/sets-raw.jsonl
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIRECTORY_ID = '70009869'
SET_CLASS = 1824


def dump(ids, client, libraries, languages, work, name):
    (work / (name + '-ids.txt')).write_text('\n'.join(ids), encoding='utf-8')
    jars = []
    for stem in ('delta-lotro-dat-utils', 'delta-common', 'delta-json', 'slf4j-api'):
        matches = list(Path(libraries).glob(stem + '-[0-9]*.jar'))
        if len(matches) != 1:
            raise SystemExit('Need exactly one %s jar in %s' % (stem, libraries))
        jars.append(str(matches[0].resolve()))
    classpath = os.pathsep.join(jars)
    subprocess.run(['javac', '--release', '8', '-cp', classpath, '-d', str(work),
                    str(HERE / 'DatSourceReader.java')], check=True)
    out = work / (name + '.jsonl')
    with out.open('wb') as handle:
        subprocess.run(['java', '-cp', str(work) + os.pathsep + classpath,
                        'DatSourceReader', str(client), languages,
                        str(work / (name + '-ids.txt'))], stdout=handle, check=True)
    records = []
    for line in out.read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        if 'error' in row:
            raise SystemExit('DAT read failed: %s' % row)
        records.append(row)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='lotro-sets-') as folder:
        work = Path(folder)
        directory = dump([DIRECTORY_ID], args.client, args.libraries, args.languages, work, 'dir')[0]
        ids = ['%08X' % int(value)
               for value in directory['properties']['Set_Directory_GameSetList']]
        records = dump(ids, args.client, args.libraries, args.languages, work, 'sets')
    sets = {row['id']: row for row in records if row.get('class_index') == SET_CLASS}
    result = {
        'schema': 1,
        'kind': 'item-sets-raw',
        'directory': directory,
        'sets': sets,
        'counts': {'directory': len(ids), 'records': len(records), 'sets': len(sets)},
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
