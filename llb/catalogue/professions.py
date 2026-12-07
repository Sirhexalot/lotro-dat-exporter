"""Build profession records from the localized labels in ``recipes.json``."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from .. import __version__

SCHEMA = 1


def build(source, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    rows = raw.get('professions') or {}
    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'professions', 'count': len(rows),
              'professions': {ident: {'id': ident, 'name': names}
                              for ident, names in rows.items()}}
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n',
                    encoding='utf-8')
    temp.replace(target)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--source', type=Path,
                        default=data / 'rezepte-2026-12-06/recipes.json')
    parser.add_argument('--output', type=Path, default=Path.home() / '.cache/llb-catalogue/professions.json')
    args = parser.parse_args()
    result = build(args.source, args.output)
    print('professions: %d -> %s' % (result['count'], args.output))


if __name__ == '__main__':
    raise SystemExit(main())
