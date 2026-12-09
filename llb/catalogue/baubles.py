"""Stage 2 for baubles: bauble skills as one entry per bauble.

A bauble is one record — no size pair, unlike mounts. The directory decides
membership: the two category-166 skills it does not list are placeholders and
stay out. The entry keeps what a bauble page reads: name and description in
three languages, the collection's own sentence on where it comes from (left out
where it only repeats the description, as the panel does), the panel flags and
the icon.

    python3 -m llb.catalogue.baubles \\
        --source ../lotro-data/baubles-raw.json \\
        --output ../lotro-data/baubles.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .names import clean_name
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')


def localized(value):
    """A client text in all three languages, cleaned the way the site shows it."""
    if not isinstance(value, dict):
        return None
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    default = value.get('value')
    result = {}
    for language in LANGUAGES:
        text = clean_name(texts.get(language) or default or '', language)
        result[language] = text or None
    return result if any(result.values()) else None


def build(source, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    records = raw.get('baubles') or {}
    rows = []
    for ident, record in sorted(records.items()):
        properties = record.get('properties') or {}
        name = localized(properties.get('Skill_Name'))
        if not name:
            continue
        entry = {'id': int(ident, 16), 'name': name,
                 'hidden': properties.get('Collection_Hide_Entry') == 1,
                 'store': properties.get('Collection_Webstore_Item') not in (None, 0)}
        description = localized(properties.get('Skill_Desc'))
        if description:
            entry['description'] = description
        # The client fills the source with the description where a bauble has no
        # own sentence; a repeated line says nothing, so it is left out (the
        # panel does the same).
        source_text = localized(properties.get('Collection_Piece_SourceDesc'))
        if source_text and source_text != description:
            entry['source'] = source_text
        icon = properties.get('Skill_Icon')
        if isinstance(icon, int) and icon:
            entry['icon'] = icon
        rows.append(entry)

    visible = sum(1 for entry in rows if not entry['hidden'])
    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'baubles',
              'count': len(rows),
              'counts': {'baubles': len(rows), 'visible': visible,
                         'hidden': len(rows) - visible,
                         'store': sum(1 for entry in rows if entry['store'])},
              'baubles': rows}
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
    parser.add_argument('--source', type=Path, default=data / 'baubles-raw.json')
    parser.add_argument('--output', type=Path, default=data / 'baubles.json')
    args = parser.parse_args()
    result = build(args.source, args.output)
    counts = result['counts']
    print('baubles: %d (%d visible, %d hidden, %d in the store) -> %s'
          % (result['count'], counts['visible'], counts['hidden'],
             counts['store'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
