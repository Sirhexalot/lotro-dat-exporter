"""Build neutral instance records and instance-to-cluster edges."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .edges import vocabulary

LANGUAGES = ('de', 'en', 'fr')


def build(source, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    instances, edges = [], []
    seen = set()
    for entry in raw['instances']:
        if entry['id'] in seen:
            continue
        seen.add(entry['id'])
        category = entry['category']
        record = {
            'id': entry['id'], 'name': entry['name'], 'cluster_id': str(category),
            'cluster': entry['cluster'], 'type': entry['type'],
            'type_label': entry['type_label'], 'group': entry['group'],
            'group_label': entry['group_label'], 'picker': entry['picker'],
            'group_sizes': entry['group_sizes'], 'max_players': entry['max_players'],
            'levels': [entry['level_min'], entry['level_max']],
            'difficulties': entry['difficulties'],
        }
        if category is None:
            record['cluster_id'] = None
            record['cluster_missing'] = True
        else:
            edges.append({
                'from': {'type': 'instance', 'id': entry['id']},
                'to': {'type': 'cluster', 'id': str(category)},
                'kind': 'part_of', 'attributes': {}, 'source': 'wj',
            })
        instances.append(record)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'instances.json').write_text(json.dumps({
        'schema': 1, 'kind': 'instances', 'count': len(instances),
        'instances': instances,
    }, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    (output / 'instance-edges.json').write_text(json.dumps({
        'schema': 1, 'kind': 'instance-edges', 'vocabulary': vocabulary(),
        'edges': edges,
    }, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    return instances, edges


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=Path.home() / '.cache/llb-catalogue')
    args = parser.parse_args()
    instances, edges = build(args.source, args.output)
    print('instances: %d, clusters: %d, part_of edges: %d -> %s' %
          (len(instances), len({row['cluster_id'] for row in instances
                               if row['cluster_id'] is not None}),
           len(edges), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
