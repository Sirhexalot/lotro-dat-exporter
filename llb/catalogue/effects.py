"""Stage 2 for effects: id, localized name and icon.

`export_effects.py` dumps the records; this module keeps the fields that set,
trait and item bonuses need. A full effect entity (duration, stats, visuals)
is a later stage.

    python3 -m llb.catalogue.effects \
        --source ../lotro-data/effects-raw.json --output ../lotro-data/effects.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')


def localized(value):
    if not isinstance(value, dict):
        return {lang: None for lang in LANGUAGES}
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    default = value.get('value')
    return {lang: (texts.get(lang) or default or '').replace('\\n', '\n')
            .strip(' \t\r\n') or None
            for lang in LANGUAGES}


def remove_marks(text):
    if text is None or '[' not in text:
        return text
    while True:
        start = text.find('[')
        if start == -1:
            return text
        end = text.find(']', start + 1)
        text = text[:start] if end == -1 else text[:start] + text[end + 1:]
        text = text.strip()


def build(source, output):
    data = json.loads(Path(source).read_text(encoding='utf-8'))
    effects = []
    for ident, row in data['effects'].items():
        props = row.get('properties') or {}
        name = localized(props.get('Effect_Name'))
        entry = {
            'id': int(ident, 16),
            'name': name,
            'icon': props.get('Effect_Icon') or None,
        }
        description = localized(props.get('Effect_Description_Override'))
        if any(description.values()):
            entry['description_override'] = description
        effects.append(entry)
    effects.sort(key=lambda entry: entry['id'])
    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'effects', 'count': len(effects),
              'effects': effects}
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
    parser.add_argument('--source', type=Path, default=data / 'effects-raw.json')
    parser.add_argument('--output', type=Path, default=data / 'effects.json')
    args = parser.parse_args()
    result = build(args.source, args.output)
    print('effects: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
