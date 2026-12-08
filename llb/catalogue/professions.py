"""Profession records: id, localized name and the client's description.

The client records are read by ``exporters/export_professions.py`` into
``professions-client.json`` (17 professions, DE/EN/FR). The recipe labels stay
as a fallback for a profession the client file does not carry.

    python3 -m llb.catalogue.professions \
        --source ../lotro-data/rezepte-2026-12-07/recipes.json \
        --client ../lotro-data/professions-client.json \
        --output ~/.cache/llb-catalogue/professions.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .. import __version__

SCHEMA = 1


def build(source, output, client_source=None):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    labels = raw.get('professions') or {}
    client = {}
    if client_source and Path(client_source).is_file():
        client = json.loads(Path(client_source).read_text(encoding='utf-8')) \
            .get('professions') or {}
    rows = {}
    for ident in sorted(set(labels) | set(client)):
        entry = client.get(ident) or {}
        name = entry.get('name') or labels.get(ident) or {}
        description = entry.get('description') or {}
        rows[ident] = {'id': ident, 'name': name, 'description': description}
    result = {'schema': SCHEMA, 'generator_version': __version__,
              'kind': 'professions', 'count': len(rows), 'professions': rows}
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n',
                    encoding='utf-8', newline='\n')
    temp.replace(target)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--source', type=Path,
                        default=data / 'rezepte-2026-12-07/recipes.json')
    parser.add_argument('--client', type=Path,
                        default=data / 'professions-client.json')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / '.cache/llb-catalogue/professions.json')
    args = parser.parse_args()
    result = build(args.source, args.output, args.client)
    print('professions: %d -> %s' % (result['count'], args.output))


if __name__ == '__main__':
    raise SystemExit(main())
