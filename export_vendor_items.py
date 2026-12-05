#!/usr/bin/env python3
"""Which vendor sells which item: vendor sell lists from the client DAT.

Companion's `vendors.xml` names the vendors and their sell-list ids; the lists
themselves are DAT class 1619 (`VendorInventory_Items`). Vendor names are
localized from `labels/<language>/npc.xml`.

Read-only. Writes `vendor-items.json` into a new directory.
"""
import argparse
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
JARS = ('delta-lotro-dat-utils', 'delta-common', 'delta-json', 'slf4j-api')
CHUNK = 400


def classpath(libraries):
    jars = []
    for stem in JARS:
        found = list(libraries.glob(stem + '-[0-9]*.jar'))
        if len(found) != 1:
            raise ValueError('Need exactly one version of %s in %s' % (stem, libraries))
        jars.append(str(found[0].resolve()))
    return os.pathsep.join(jars)


def read_lists(client, cp, work, ids):
    path = work / 'ids.txt'
    path.write_text('\n'.join('%08X' % i for i in sorted(ids)) + '\n', encoding='utf-8')
    result = subprocess.run(
        ['java', '-cp', str(work) + os.pathsep + cp, 'DatSourceReader', str(client), 'de', str(path)],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True)
    rows = {}
    for line in result.stdout.decode('utf-8').splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get('error'):
            continue
        rows[row['id']] = [int(i) & 0xffffffff for i in (row.get('properties') or {}).get('VendorInventory_Items') or []]
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, required=True)
    parser.add_argument('--lore', type=Path, required=True)
    parser.add_argument('--languages', nargs='+', default=['de', 'en', 'fr'])
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Output directory already exists')

    text = (args.lore / 'vendors.xml').read_text(encoding='utf-8')
    vendors = {}
    for raw, body in re.findall(r'<vendor\b([^>]*)>(.*?)</vendor>', text, re.S):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', raw))
        ident = attrs.get('id')
        if not ident:
            continue
        lists = [int(i) for i in re.findall(r'sellListId="(\d+)"', body)]
        vendors['%08X' % (int(ident) & 0xffffffff)] = {'name': attrs.get('name') or '', 'lists': lists}

    names = {}
    for lang in args.languages:
        found = {}
        path = args.lore / 'labels' / lang / 'npc.xml'
        if path.is_file():
            for key, value in re.findall(r'<label key="([^"]+)" value="([^"]*)"', path.read_text(encoding='utf-8')):
                found[key] = value
        names[lang] = found

    lists = {i for vendor in vendors.values() for i in vendor['lists']}
    work = Path(tempfile.mkdtemp(prefix='vendors-'))
    cp = classpath(args.libraries)
    subprocess.run(['javac', '--release', '8', '-cp', cp, '-d', str(work),
                    str(HERE / 'DatSourceReader.java')], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sold = {}
    for start in range(0, len(lists), CHUNK):
        chunk = list(sorted(lists))[start:start + CHUNK]
        sold.update(read_lists(args.client, cp, work, chunk))

    by_item = {}
    for vendor_id, vendor in vendors.items():
        decimal = str(int(vendor_id, 16))
        label = {lang: (names[lang].get(decimal) or vendor['name']) for lang in args.languages}
        vendor['n'] = label
        for list_id in vendor['lists']:
            for item in sold.get('%08X' % (list_id & 0xffffffff), []):
                by_item.setdefault('%08X' % item, []).append(vendor_id)

    payload = {
        'vendors': {vid: {'n': v['n']} for vid, v in vendors.items()},
        'items': by_item,
        'manifest': {
            'created_utc': datetime.now(timezone.utc).isoformat(),
            'vendors': len(vendors),
            'sell_lists': len(lists),
            'items': len(by_item),
            'languages': args.languages,
        },
    }
    args.output.mkdir(parents=True)
    (args.output / 'vendor-items.json').write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print('written: %s (%d vendors, %d items)' % (args.output / 'vendor-items.json', len(vendors), len(by_item)))


if __name__ == '__main__':
    main()
