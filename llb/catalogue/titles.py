"""Titles as the site's title catalogue reads them.

The client stores a title as a template (`${RANK}${NAME}${SURNAME}, Honorary
Shirriff`); the game fills rank, name and surname at runtime. This module keeps
what the player reads (the template and the rendered part, with both gendered
forms), whether the title goes before or after the name, the category by its
English client name, the description, icon and exclusion group.

    python3 -m llb.catalogue.titles \
        --source ../lotro-data/titles-raw.json \
        --enums ../lotro-data/enums/enum-names.json \
        --output ../lotro-data/titles.json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
TAG = re.compile(r'\[[A-Za-z]{1,4}\]')


def render_option(match):
    """One client option: `${CLASS:a|b[C]|c}` -> `a / b / c`.

    The client fills these at runtime (class, race, rank, name, surname); the
    display shows every choice, which is how Companion renders titles too.
    """
    inner = match.group(1)
    if ':' not in inner:
        return ''
    choices = inner.split(':', 1)[1].split('|')
    parts = [TAG.sub('', choice).strip() for choice in choices]
    return ' / '.join(part for part in parts if part)


def strip_rank(match):
    """Drop the rank/name/surname block, keeping a leading mark and its space."""
    prefix = match.group('pre')
    return prefix + ' ' if prefix else ''


def render_title(text):
    """The displayed title, with the runtime placeholders removed.

    Two shapes arrive from the client: a template
    (`${RANK}${NAME}${SURNAME}, ${NAME:der[m]|die[f]} Verlockende`) and, when no
    gendered choice was involved, the same text already spelled out
    (`RANK NAME SURNAME the Alluring`). Both reduce to the part a player sees.
    """
    text = text or ''
    # The rank/name/surname block stands before the comma; a leading mark
    # (`*` in some French titles) belongs to the displayed title.
    text = re.sub(r'^(?P<pre>[^\w$]*)\$\{RANK\}.*?,\s*', strip_rank, text)
    text = re.sub(r'^RANK NAME SURNAME[,;]?\s*', '', text)
    text = re.sub(r'\$\{([^}]*)\}', render_option, text)
    text = TAG.sub('', text).replace(' ,', '')
    text = re.sub(r'\s{2,}', ' ', text).strip()
    return text.lstrip(',;:').strip().strip('/').strip()


def placement_of(value):
    """Whether the title is shown before or after the character's name.

    A template beginning with the name block (after the rank block) shows the
    rest after the name; static text before the name block goes before it.
    """
    if not isinstance(value, dict):
        return None
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    text = (texts.get('en') or value.get('value') or '').strip()
    if not text:
        return None
    if re.match(r'^(?P<pre>[^\w$]*)(?:\$\{RANK\}(?:\$\{RANK[^}]*\})?)?'
                r'(?:\$\{NAME\}|\bNAME\b)', text):
        return 'after'
    return 'before'


def localized(value, render=render_title):
    if not isinstance(value, dict):
        return {lang: None for lang in LANGUAGES}
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    default = value.get('value')
    result = {}
    for lang in LANGUAGES:
        text = (texts.get(lang) or default or '')
        text = re.sub(r'\s{2,}', ' ', render(text)).strip()
        result[lang] = text or None
    return result


def build(source, enums_path, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))['titles']
    enums = json.loads(Path(enums_path).read_text(encoding='utf-8'))
    categories = {code: (texts.get('en') or '')
                  for code, texts in (enums.get('TitleCategory') or {}).items()}
    groups = {code: (texts.get('en') or '')
              for code, texts in (enums.get('TitleExclusionGroup') or {}).items()}

    titles = {}
    for ident, properties in raw.items():
        category_code = properties.get('Title_Category')
        template = localized(properties.get('Title_String'),
                             lambda text: re.sub(r'\s{2,}', ' ', text or '').strip())
        placement = placement_of(properties.get('Title_String'))
        entry = {'id': int(ident, 16),
                 'name': localized(properties.get('Title_String')),
                 'category': categories.get(str(category_code), ''),
                 'icon': properties.get('Title_Icon')}
        if placement:
            entry['placement'] = placement
        if any(template.values()):
            entry['template'] = template
        description = localized(properties.get('Title_Description'),
                                lambda text: text)
        if any(description.values()):
            entry['description'] = description
        group = properties.get('Title_Exclusion_Group')
        if group:
            entry['exclusion_group'] = {'code': group,
                                        'key': groups.get(str(group), '')}
            entry['priority'] = properties.get('Title_Priority')
        titles[ident] = entry

    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'titles', 'count': len(titles),
              'titles': titles}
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
    parser.add_argument('--source', type=Path, default=data / 'titles-raw.json')
    parser.add_argument('--enums', type=Path,
                        default=data / 'enums' / 'enum-names.json')
    parser.add_argument('--output', type=Path, default=data / 'titles.json')
    args = parser.parse_args()
    result = build(args.source, args.enums, args.output)
    print('titles: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
