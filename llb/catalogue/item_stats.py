"""Stage 2 for item stats: the client stat export as a neutral file.

The exporter's `items-stats.json` already uses the import's symbolic stat keys
(`MIGHT`, `VITALITY`, …), so no mapping is needed. This module only renames the
two compact keys and keeps labels and manifest.

    python3 -m llb.catalogue.item_stats \
        --source ~/Developer/Lotro/lotro-data/item-stats.json \
        --output ~/.cache/llb-catalogue
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SCHEMA = 1


def item_to_catalogue(record):
    """Accepts the neutral export (`item_level`/`stats`/`curves`) and the old
    compact one (`l`/`s`)."""
    out = {}
    if 'l' in record:
        out['item_level'] = record['l']
    elif 'item_level' in record:
        out['item_level'] = record['item_level']
    if 's' in record:
        out['stats'] = record['s']
    elif 'stats' in record:
        out['stats'] = record['stats']
    if 'curves' in record:
        out['curves'] = record['curves']
    return out


def item_to_source(record):
    out = {}
    if 'item_level' in record:
        out['l'] = record['item_level']
    if 'stats' in record:
        out['s'] = record['stats']
    if 'curves' in record:
        out['curves'] = record['curves']
    return out


def build(source, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    items = raw.get('items') or {}
    catalogue = {
        'schema': SCHEMA,
        'kind': 'item-stats',
        'count': len(items),
        'manifest': raw.get('manifest') or {},
        'labels': raw.get('labels') or {},
        'items': {ident: item_to_catalogue(record) for ident, record in items.items()},
    }
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    target = output / 'item-stats.json'
    temp = target.with_name(target.name + '.new')
    with temp.open('w', encoding='utf-8') as handle:
        json.dump(catalogue, handle, ensure_ascii=False, separators=(',', ':'))
        handle.write('\n')
    temp.replace(target)
    return catalogue


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data'
                        / 'item-stats.json')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / '.cache/llb-catalogue')
    args = parser.parse_args()
    catalogue = build(args.source, args.output)
    print('item stats: %d -> %s' % (catalogue['count'], args.output / 'item-stats.json'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
