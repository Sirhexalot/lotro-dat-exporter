"""Stage 2 for dungeons: the client's interior areas as a flat list.

The raw export holds all 1,325 class-691 records. This stage keeps name,
parent, minimum level, summoning and outfit flags, the map data ids and the
trait required to enter where the client names one; the parent and the trait
are resolved to their names when they are in the export. A record without a
name keeps its id as the last resort, never a guessed name.

The dungeon list is the client's own set of interiors; it is not the
instance-finder selection and not a claim that every entry is playable.

    python3 -m llb.catalogue.dungeons \
        --source ../lotro-data/dungeons-raw.json \
        --traits ~/.cache/llb-catalogue/traits.json \
        --output ~/.cache/llb-catalogue/dungeons.json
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
    """The client text per language; an untranslated entry fills its gaps.

    The 09.12.2026 client ships one dungeon ("Falinda Gawkes's House") with a
    German label only, so the missing languages use the same text.
    """
    if not isinstance(value, dict):
        return None
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    default = value.get('value')
    result = {}
    for language in LANGUAGES:
        text = clean_name(texts.get(language) or default or '', language)
        result[language] = text or None
    if any(result.values()):
        raw = next((texts[language] or default for language in ('en', 'de', 'fr')
                    if texts.get(language) or default), '')
        for language in LANGUAGES:
            if not result[language]:
                text = clean_name(raw, language)
                result[language] = text or None
        return result if any(result.values()) else None
    return None


def build(source, traits_path=None):
    payload = json.loads(Path(source).read_text(encoding='utf-8'))
    rows = payload.get('dungeons') or {}
    traits = {}
    if traits_path and Path(traits_path).is_file():
        trait_rows = json.loads(Path(traits_path).read_text(encoding='utf-8')).get('traits') or []
        traits = {int(entry['id']): entry.get('name') for entry in trait_rows
                  if isinstance(entry, dict) and entry.get('name')}
    names = {ident: localized((row.get('properties') or {}).get('Dungeon_Name'))
             for ident, row in rows.items()}
    entries = {}
    for ident, row in sorted(rows.items()):
        properties = row.get('properties') or {}
        name = names.get(ident)
        if not name:
            continue
        entry = {'id': int(ident, 16), 'name': name}
        parent = properties.get('Dungeon_ParentDungeon')
        if isinstance(parent, int) and parent:
            parent_id = '%08X' % parent
            entry['parent'] = {'id': int(parent_id, 16), 'name': names.get(parent_id)}
        level = properties.get('Area_AggroPing_MinLevelAllowed')
        if isinstance(level, int) and level > 0:
            entry['min_level'] = level
        if properties.get('Area_AllowSummoning') == 1:
            entry['summoning'] = True
        if properties.get('Area_Allow_Outfits') == 1:
            entry['outfits'] = True
        mounts = properties.get('Dungeon_Allowed_Mount_Types')
        if isinstance(mounts, int) and mounts:
            entry['mount_types'] = mounts
        required = properties.get('Area_RequiredCharacteristicDID')
        if isinstance(required, int) and required:
            trait_id = int('%08X' % (required & 0xffffffff), 16)
            entry['requires'] = {'id': trait_id, 'name': traits.get(trait_id)}
        for field, key in (('Dungeon_MapData', 'map_data'),
                           ('Dungeon_MiniMapData', 'minimap_data')):
            value = properties.get(field)
            if isinstance(value, int) and value:
                entry[key] = value
        entries[ident] = entry

    return {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'dungeons',
            'count': len(entries), 'dungeons': entries,
            'counts': {'dungeons': len(entries),
                       'named_in_client': payload.get('named'),
                       'with_parent': sum(1 for entry in entries.values() if entry.get('parent')),
                       'with_level': sum(1 for entry in entries.values() if entry.get('min_level')),
                       'with_map_data': sum(1 for entry in entries.values() if entry.get('map_data')),
                       'with_requires': sum(1 for entry in entries.values() if entry.get('requires'))}}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--traits', type=Path, default=None,
                        help='traits.json of the same build, for required characteristic names')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / '.cache/llb-catalogue/dungeons.json')
    args = parser.parse_args()
    result = build(args.source, args.traits)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=0) + '\n',
                           encoding='utf-8', newline='\n')
    print('dungeons: %(dungeons)d, %(with_parent)d with parent, %(with_level)d with level, '
          '%(with_map_data)d with map data' % result['counts'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
