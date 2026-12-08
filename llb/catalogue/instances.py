"""Build neutral instance records and instance-to-cluster edges."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .edges import vocabulary
from .. import __version__

LANGUAGES = ('de', 'en', 'fr')


def quest_paths(catalogue_path):
    """Quest id -> its area path keys, from the catalogue index."""
    path = Path(catalogue_path)
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding='utf-8'))
    rows = (data.get('quests') or {}).get('de') or []
    return {row['id']: [part['key'] for part in row.get('path') or []]
            for row in rows}


def build(source, output, catalogue_path=None):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    paths = quest_paths(catalogue_path) if catalogue_path else {}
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
            'quest': entry.get('quest'),
            'quests': entry.get('quests') or [],
            'description': entry.get('description') or {},
            'duration_minutes': entry.get('duration_minutes'),
            'path': paths.get(entry.get('quest')) or [],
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
        'schema': 1, 'generator_version': __version__, 'kind': 'instances', 'count': len(instances),
        'instances': instances,
    }, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    (output / 'instance-edges.json').write_text(json.dumps({
        'schema': 1, 'generator_version': __version__, 'kind': 'instance-edges', 'vocabulary': vocabulary(),
        'edges': edges,
    }, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    return instances, edges


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=Path.home() / '.cache/llb-catalogue')
    parser.add_argument('--catalogue', type=Path, default=None,
                        help='catalogue.json of this build, for the quest path')
    args = parser.parse_args()
    catalogue_path = args.catalogue or (args.output / 'catalogue.json')
    instances, edges = build(args.source, args.output, catalogue_path)
    print('instances: %d, clusters: %d, part_of edges: %d -> %s' %
          (len(instances), len({row['cluster_id'] for row in instances
                               if row['cluster_id'] is not None}),
           len(edges), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
