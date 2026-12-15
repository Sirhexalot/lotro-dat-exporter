"""Stage 2 for hobbies: which item turns up where, and at which proficiency.

The raw export holds the client's two hobby records, their find profiles, the
area records the profiles name and the items. This stage turns that into the
shape a page needs:

* one entry per hobby with its name, minimum level, icons, titles and items;
* `item_sources`: for every item, the areas a hobby profile offers it in, with
  the proficiency window and the profile's selection weight.

Nothing is derived from names. The area is the profile's `Hobby_Territory`
record; `catalogue_area` is set only when all three localized names equal an
area of the catalogue's own tree, so a page can link the area without guessing.
The weight is the profile's draw weight, never a probability, and the window is
the proficiency range the game states.

    python3 -m llb.catalogue.hobbies \
        --source ../lotro-data/hobbies-raw.json \
        --items ~/.cache/llb-catalogue/items.json \
        --catalogue ~/.cache/llb-catalogue/catalogue.json \
        --output ~/.cache/llb-catalogue/hobbies.json
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from .names import clean_name
from .titles import localized as title_localized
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


def hobby_key(name):
    """`birding`/`fishing` from the client's English hobby name, for stable keys."""
    text = ((name or {}).get('en') or '').strip().lower()
    return text or None


def area_lookup(catalogue_path):
    """English area name -> the catalogue's own area label set."""
    if not catalogue_path or not Path(catalogue_path).is_file():
        return {}
    payload = json.loads(Path(catalogue_path).read_text(encoding='utf-8'))
    found = {}
    for english, names in (payload.get('area_names') or {}).items():
        found[english] = names
    return found


def item_names(items_path):
    if not items_path or not Path(items_path).is_file():
        return {}
    payload = json.loads(Path(items_path).read_text(encoding='utf-8'))
    return {ident: (entry.get('name') or {}) for ident, entry in (payload.get('items') or {}).items()}


def build(raw, items_path=None, catalogue_path=None):
    payload = json.loads(Path(raw).read_text(encoding='utf-8'))
    territories = {}
    for ident, row in (payload.get('territories') or {}).items():
        name = localized((row.get('properties') or {}).get('Area_Name'))
        if name:
            territories[ident] = name
    profiles = {}
    for ident, row in (payload.get('profiles') or {}).items():
        profiles[ident] = (row.get('properties') or {}).get('HobbyRewardProfile_ItemArray') or []
    titles = {}
    for ident, row in (payload.get('titles') or {}).items():
        name = title_localized((row.get('properties') or {}).get('Title_String'))
        if any(name.values()):
            titles[ident] = name
    names = item_names(items_path)
    areas = area_lookup(catalogue_path)

    hobbies, sources = {}, defaultdict(list)
    for ident, row in sorted((payload.get('hobbies') or {}).items()):
        properties = row.get('properties') or {}
        name = localized(properties.get('Hobby_Name'))
        entry = {'id': int(ident, 16), 'key': hobby_key(name), 'name': name}
        description = localized(properties.get('Hobby_Description'))
        if description:
            entry['description'] = description
        if isinstance(properties.get('Hobby_MinLevel'), int):
            entry['min_level'] = properties['Hobby_MinLevel']
        for field, key in (('Hobby_Icon', 'icon'), ('Hobby_SmallIcon', 'small_icon')):
            value = properties.get(field)
            if isinstance(value, int) and value:
                entry[key] = value
        hobby_titles = []
        for titel in properties.get('Hobby_TitleList') or []:
            if not isinstance(titel, dict) or not titel.get('Hobby_Title'):
                continue
            titel_id = '%08X' % titel['Hobby_Title']
            hobby_titles.append({'id': int(titel_id, 16),
                                 'proficiency': titel.get('Hobby_Proficiency'),
                                 'name': titles.get(titel_id)})
        if hobby_titles:
            entry['titles'] = hobby_titles
        entry['items'] = sorted({int(value) for value in properties.get('Hobby_ItemList') or []
                                 if isinstance(value, int) and value})
        seen_areas = set()
        rows = []
        windows = set()
        for link in properties.get('Hobby_TreasureProfileList') or []:
            if not isinstance(link, dict):
                continue
            area = '%08X' % link['Hobby_Territory'] if link.get('Hobby_Territory') else None
            profile = '%08X' % link['Hobby_TreasureProfile'] if link.get('Hobby_TreasureProfile') else None
            if area:
                seen_areas.add(area)
            for item in profiles.get(profile) or []:
                if not isinstance(item, dict) or not item.get('HobbyRewardProfile_Item'):
                    continue
                item_id = '%08X' % item['HobbyRewardProfile_Item']
                window = (item_id, area, profile,
                          item.get('HobbyRewardProfile_MinProficiency'),
                          item.get('HobbyRewardProfile_MaxProficiency'),
                          item.get('HobbyRewardProfile_Weight'))
                if window in windows:
                    continue
                windows.add(window)
                rows.append(window)
                area_name = territories.get(area) if area else None
                source = {'hobby': entry.get('key') or ident,
                          'area': int(area, 16) if area else None,
                          'names': area_name,
                          'min': item.get('HobbyRewardProfile_MinProficiency'),
                          'max': item.get('HobbyRewardProfile_MaxProficiency'),
                          'weight': item.get('HobbyRewardProfile_Weight')}
                match = areas.get((area_name or {}).get('en') or '')
                if match:
                    source['catalogue_area'] = match
                sources[item_id].append(source)
        entry['region_count'] = len(seen_areas)
        entry['item_count'] = len({row[0] for row in rows})
        hobbies[ident] = entry

    for item_id, rows in sources.items():
        rows.sort(key=lambda row: ((row['names'] or {}).get('en') or '',
                                   row['min'] if row['min'] is not None else -1,
                                   row['max'] if row['max'] is not None else -1))
    item_sources = {}
    for item_id, rows in sources.items():
        entry = {'regions': rows}
        if names.get(item_id):
            entry['name'] = names[item_id]
        item_sources[item_id] = entry

    return {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'hobbies',
            'count': len(hobbies), 'hobbies': hobbies,
            'counts': {'hobbies': len(hobbies),
                       'regions': len(territories),
                       'profiles': len(profiles),
                       'items': len(item_sources),
                       'items_in_catalogue': sum(1 for key in item_sources if names.get(key)),
                       'regions_matched': sum(1 for rows in item_sources.values()
                                              for row in rows['regions']
                                              if row.get('catalogue_area'))},
            'item_sources': item_sources}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--items', type=Path, default=None,
                        help='items.json of the same build, for the item names')
    parser.add_argument('--catalogue', type=Path, default=None,
                        help='catalogue.json of the same build, for the area names')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / '.cache/llb-catalogue/hobbies.json')
    args = parser.parse_args()
    result = build(args.source, args.items, args.catalogue)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=0) + '\n',
                           encoding='utf-8', newline='\n')
    print('hobbies: %(hobbies)d, %(regions)d regions, %(items)d items, '
          '%(items_in_catalogue)d named, %(regions_matched)d region rows matched'
          % result['counts'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
