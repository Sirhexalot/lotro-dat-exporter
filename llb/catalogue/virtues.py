"""Virtues as records: id and name, the targets of the `grants` edges.

The reward tables name the virtue a quest or deed grants; this stage gives each
of them a record so the edge points at something the dataset holds. There are
20 virtues and nothing else to store.

    python3 -m llb.catalogue.virtues \
        --source ../lotro-data/rewards-2026-12-07/rewards.json \
        --output ~/.cache/llb-catalogue
"""
from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path
from .. import __version__

DATA = Path.home() / 'Developer/Lotro/lotro-data'
SOURCE = DATA / 'rewards-2026-12-07/rewards.json'
LANGUAGES = ('de', 'en', 'fr')
SCHEMA = 1


def clean(text):
    """Client reward text: entities out, whitespace collapsed."""
    text = html.unescape(str(text or ''))
    text = re.sub(r'\s+', ' ', text).strip()
    # A hyphen before a client line break belongs to the word: "Einfühlungs-
    # vermögen" is one German compound.
    return re.sub(r'- (?=\w)', '-', text)


def build(source, output):
    virtues = json.loads(Path(source).read_text(encoding='utf-8')).get('virtues') or {}
    rows = []
    for ident, entry in virtues.items():
        names = {}
        for language in LANGUAGES:
            value = ((entry.get('n') or {}).get(language)
                     or (entry.get('n') or {}).get('en') or '')
            names[language] = clean(value)
        if not (names['de'] or names['en']):
            continue
        rows.append({'id': str(ident), 'name': names})
    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'virtues', 'count': len(rows),
              'virtues': rows}
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    path = output / 'virtues.json'
    temp = path.with_name(path.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(path)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path, default=SOURCE)
    parser.add_argument('--output', type=Path, default=Path.home() / '.cache/llb-catalogue')
    args = parser.parse_args()
    result = build(args.source, args.output)
    print('virtues: %d -> %s' % (result['count'], args.output / 'virtues.json'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
