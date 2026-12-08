"""Disenchantment results as the site's breakdown reads them.

    python3 -m llb.catalogue.disenchantments \
        --source ../lotro-data/disenchantments-raw.json \
        --items ../lotro-data/items-meta.json \
        --output ../lotro-data/disenchantments.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from .. import __version__

SCHEMA = 1


def build(source, items_path, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))['items']
    items = {}
    if items_path and Path(items_path).is_file():
        for entry in json.loads(Path(items_path).read_text(encoding='utf-8'))['items']:
            items[str(entry['id'])] = entry.get('name') or {}
    entries = []
    for ident, row in raw.items():
        entry = {'source': int(ident, 16)}
        name = row.get('name') or {}
        if isinstance(name, dict):
            entry['source_name'] = name.get('texts') or {}
        if row.get('result'):
            entry['result'] = row['result']
            entry['quantity'] = row.get('value') or 1
            result_name = items.get(str(row['result'])) or {}
            if result_name:
                entry['result_name'] = result_name
        if row.get('trophy_list'):
            entry['trophy_list'] = row['trophy_list']
        entries.append(entry)
    entries.sort(key=lambda entry: entry['source'])
    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'disenchantments', 'count': len(entries),
              'entries': entries}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--source', type=Path, default=data / 'disenchantments-raw.json')
    parser.add_argument('--items', type=Path, default=data / 'items-meta.json')
    parser.add_argument('--output', type=Path, default=data / 'disenchantments.json')
    args = parser.parse_args()
    result = build(args.source, args.items, args.output)
    print('disenchantments: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
