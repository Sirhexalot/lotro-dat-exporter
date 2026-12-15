"""Virtues as records: id, name and the client trait behind each one.

The reward tables name the virtue a quest or deed grants; this stage gives each
of them a record so the edge points at something the dataset holds. The 20
virtues are joined to their client trait record through the virtue map's
property id, adding the trait's description, icon, minimum level and rank cap
where the trait is in the same build.

    python3 -m llb.catalogue.virtues \
        --source ../lotro-data/rewards-2026-12-07/rewards.json \
        --traits ~/.cache/llb-catalogue/traits.json \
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


def build(source, output, traits_path=None):
    virtues = json.loads(Path(source).read_text(encoding='utf-8')).get('virtues') or {}
    trait_by_property = {}
    if traits_path and Path(traits_path).is_file():
        trait_rows = json.loads(Path(traits_path).read_text(encoding='utf-8')).get('traits') or []
        trait_by_property = {str(row['virtue_property_id']): row for row in trait_rows
                             if isinstance(row, dict) and row.get('virtue_property_id')}
    rows = []
    for ident, entry in virtues.items():
        names = {}
        for language in LANGUAGES:
            value = ((entry.get('n') or {}).get(language)
                     or (entry.get('n') or {}).get('en') or '')
            names[language] = clean(value)
        if not (names['de'] or names['en']):
            continue
        record = {'id': str(ident), 'name': names}
        trait = trait_by_property.get(str(ident))
        if trait:
            record['trait_id'] = trait.get('id')
            if trait.get('description'):
                record['description'] = trait['description']
            if trait.get('tiers') is not None:
                record['max_rank'] = trait['tiers']
            if trait.get('min_level') is not None:
                record['min_level'] = trait['min_level']
            if trait.get('icon'):
                record['icon'] = trait['icon']
        rows.append(record)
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
    parser.add_argument('--traits', type=Path, default=None,
                        help='traits.json of the same build, for descriptions and ranks')
    parser.add_argument('--output', type=Path, default=Path.home() / '.cache/llb-catalogue')
    args = parser.parse_args()
    traits = args.traits
    if traits is None and (args.output / 'traits.json').is_file():
        traits = args.output / 'traits.json'
    result = build(args.source, args.output, traits)
    print('virtues: %d -> %s' % (result['count'], args.output / 'virtues.json'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
