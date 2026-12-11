"""Stage 2 for emotes: command, description, source and flags.

The raw export holds all 276 class-1049 records. This stage keeps what a page
can show: the command, the description, where it comes from, whether it must be
granted, whether it works mounted and its icon. No store or hidden flag is
derived: those properties are not on the emote record.

    python3 -m llb.catalogue.emotes \
        --source ../lotro-data/emotes-raw.json \
        --output ~/.cache/llb-catalogue/emotes.json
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
    if not isinstance(value, dict):
        return None
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    default = value.get('value')
    result = {}
    for language in LANGUAGES:
        text = clean_name(texts.get(language) or default or '', language)
        result[language] = text or None
    return result if any(result.values()) else None


def build(source):
    payload = json.loads(Path(source).read_text(encoding='utf-8'))
    entries = {}
    for ident, row in sorted((payload.get('emotes') or {}).items()):
        properties = row.get('properties') or {}
        command = None
        value = properties.get('Emote_CommandString')
        command_entries = value if isinstance(value, list) else [value]
        for entry in command_entries:
            text = None
            if isinstance(entry, dict):
                text = (entry.get('texts') or {}).get('en') or entry.get('value')
            elif isinstance(entry, str):
                text = entry
            if isinstance(text, str) and text.strip():
                command = text.strip().lstrip('/')
                break
        description = localized(properties.get('Emote_Description'))
        if not command and not description:
            continue
        entry = {'id': int(ident, 16)}
        if command:
            entry['command'] = command
        if description:
            entry['description'] = description
        text = localized(properties.get('Emote_SourceText'))
        if text:
            entry['source_text'] = text
        if properties.get('Emote_MustBeGranted') == 1:
            entry['must_be_granted'] = True
        if properties.get('Emote_AllowedWhileMounted') == 1:
            entry['mounted'] = True
        icon = properties.get('Emote_IconImage')
        if isinstance(icon, int) and icon:
            entry['icon'] = icon
        entries[ident] = entry

    return {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'emotes',
            'count': len(entries), 'emotes': entries,
            'counts': {'emotes': len(entries),
                       'with_command': sum(1 for entry in entries.values() if entry.get('command')),
                       'granted': sum(1 for entry in entries.values()
                                      if entry.get('must_be_granted')),
                       'mounted': sum(1 for entry in entries.values() if entry.get('mounted')),
                       'with_source_text': sum(1 for entry in entries.values()
                                               if entry.get('source_text'))}}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path,
                        default=Path.home() / '.cache/llb-catalogue/emotes.json')
    args = parser.parse_args()
    result = build(args.source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=0) + '\n',
                           encoding='utf-8', newline='\n')
    print('emotes: %(emotes)d, %(with_command)d with command, %(granted)d granted, '
          '%(mounted)d mounted' % result['counts'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
