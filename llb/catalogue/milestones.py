"""Join milestone and camp site records to their client positions and areas."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from .. import __version__
from .names import clean_name

KINDS = {3: 'milestone', 12: 'camp_site'}
LANGUAGES = ('de', 'en', 'fr')


def localised_name(value):
    texts = (value or {}).get('texts') or {}
    return {lang: clean_name(texts.get(lang), lang) or None for lang in LANGUAGES}


def build(source, positions_path, landblocks_path, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    blocks = json.loads(Path(landblocks_path).read_text(encoding='utf-8'))['regions']
    records = {}
    for ident, row in sorted(raw['milestones'].items()):
        props = row['properties']
        link = props.get('Milestone_TravelLink')
        records[ident] = {
            'id': int(ident, 16),
            'kind': KINDS.get(link, 'unknown'),
            'travel_link': link,
            'name': localised_name(props.get('Name')),
            'positions': [],
        }

    counts = Counter({'milestone': 0, 'camp_site': 0, 'unknown': 0, 'layered': 0})
    with Path(positions_path).open(encoding='utf-8') as positions:
        for line in positions:
            point = json.loads(line)
            entry = records.get(point.pop('did'))
            if entry is None:
                continue
            area = blocks.get(str(point['region']), {}).get(
                f"{point['block_x']},{point['block_y']}")
            if area:
                point['area_id'] = area
            entry['positions'].append(point)
            counts[entry['kind']] += 1
            counts['layered'] += bool(point['layer'])

    payload = {
        'schema': 1, 'generator_version': __version__, 'kind': 'milestones',
        'count': len(records),
        'position_counts': dict(counts),
        'milestones': list(records.values()),
    }
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(output)
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--positions', type=Path, required=True)
    parser.add_argument('--landblocks', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = build(args.source, args.positions, args.landblocks, args.output)
    counts = result['position_counts']
    print('milestones: %d milestone and %d camp site positions (%d layered, %d unknown) -> %s'
          % (counts['milestone'], counts['camp_site'], counts['layered'],
             counts['unknown'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
