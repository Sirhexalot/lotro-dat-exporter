"""Build playable race records from ``races-raw.json``.

``RaceTable_MonsterPlayExaminationName`` is a localized client examination
phrase, not an official display name. We remove its article and gender tags and
capitalize the remaining noun. If the source has no localized text, the name
stays empty rather than being guessed.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from .. import __version__

SCHEMA = 1
RACE_KEYS = ('man', 'elf', 'dwarf', 'hobbit', 'beorning', 'highelf',
             'stoutaxedwarf', 'riverhobbit')
ARTICLES = re.compile(r'^(?:a|an|ein|eine|einer|eines|einem|einen|un|une|le|la)\s+', re.I)
GENDER = re.compile(r'\[(?:n|m|f|v)\]', re.I)


def localized_name(value):
    """Derive the localized noun from the client's examination phrase."""
    texts = value.get('texts') if isinstance(value, dict) else {}
    if not isinstance(texts, dict):
        return {'de': None, 'en': None, 'fr': None}
    result = {}
    for locale in ('de', 'en', 'fr'):
        text = texts.get(locale)
        if not isinstance(text, str) or not text.strip():
            result[locale] = None
            continue
        text = GENDER.sub('', text).strip()
        text = ARTICLES.sub('', text, count=1).strip()
        result[locale] = text[:1].upper() + text[1:] if text else None
    return result


def build(source, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    records = raw.get('races') or {}
    races = {}
    code_order = {code: key for code, key in
                  zip(sorted(record.get('code') for record in records.values()
                             if record.get('code') is not None), RACE_KEYS)}
    for ident, record in records.items():
        key = code_order.get(record.get('code'))
        name_source = record.get('RaceTable_MonsterPlayExaminationName') or record.get('name')
        races[ident] = {
            'id': ident,
            'code': record.get('code'),
            'key': key,
            'name': localized_name(name_source),
        }
    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'races', 'count': len(races), 'races': races}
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
    parser.add_argument('--source', type=Path, default=data / 'races-raw.json')
    parser.add_argument('--output', type=Path, default=Path.home() / '.cache/llb-catalogue/races.json')
    args = parser.parse_args()
    result = build(args.source, args.output)
    print('races: %d -> %s' % (result['count'], args.output))


if __name__ == '__main__':
    raise SystemExit(main())
