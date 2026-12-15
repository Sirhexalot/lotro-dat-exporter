"""Stage 2 for birds: the 470 hobby bird records from the client's raw hobby export.

The raw export (`hobbies-raw.json` from `exporters/export_hobbies.py`) holds the
bird records next to the fishing catches and the four hobby tools. A bird is a
class-796 item record whose `Hobby_Birding_BirdType` is positive: exactly the
470 records whose English `Description` is the five-line bird block
(Class / Subclass / Type / Found in / Habitats); the fishing catches carry 0 or
no bird type. The block is localized; German and French use their own labels
(`Gattung`/`Familie`/`Type`, `Fundort`/`Fundorte`, `Lebensraum`/`Lebensräume`,
`Sous-classe`/`Habitat(s)`, with NBSP before the colon in French). Every field
is parsed from that text, never from an invented mapping.

Other sources:

* `Hobby_Birding_BirdType` is a numeric client code (470 distinct codes on
  470 birds) whose Enum Mapper table 587203737 (`HobbyBirdType`, 475 entries)
  gives literal, non-localized identifiers such as `Brambling`, `jackdaw` and
  `orthon_drake`; all 470 used codes resolve. `bird_type` stays the number and
  `bird_type_label` carries the exact client enum text. `Hobby_Birding_BirdCall`
  is a Data File ID (65 distinct sound codes shared by several birds); the
  client has no name or localization table for it, so it stays numeric.
* `Item_Quality` resolves through the client's `ItemQuality` enum
  (`enums/enum-names.json`, enum 587202663). The quality key follows the item
  export (`COMMON`, `UNCOMMON`, `RARE`, `INCOMPARABLE`).
* `Hobby_Birding_ElvishName` is a two-line text: the Elvish name and a
  parenthesized localized gloss. Both stay separated; the Elvish name can
  differ between the language texts (77 of 470 records), so it is kept per
  language.
* Icons: `Icon_Layer_ImageDID` (identical to `Hobby_Reward_Icon` in all 470
  records), `Hobby_Reward_Icon_Large` and `Icon_Layer_BackgroundDID`.
* Relations: the bird's own id is the class-796 item id in `items.json`; its
  hobby find profile rows in `hobbies.json` (`item_sources`) name the hobby
  (`birding`) and the catalogue areas with proficiency window and weight. The
  area key comes from `catalogue.json`'s `area_tree` when the three localized
  area names match.

Names are cleaned with `llb.catalogue.names.clean_name` (the raw item names
carry the client's `[e]`/`[fn]`/`[mn]` tags). The raw description block is kept
beside its parsed fields with real line breaks. A field the client does not
state is absent, never 0 or "unknown".

    python3 -m llb.catalogue.birds \\
        --source ../lotro-data/hobbies-raw.json \\
        --items ~/.cache/llb-catalogue/items.json \\
        --hobbies ~/.cache/llb-catalogue/hobbies.json \\
        --catalogue ~/.cache/llb-catalogue/catalogue.json \\
        --enums ../lotro-data/enums/enum-names.json \\
        --output ~/.cache/llb-catalogue/birds.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from .names import clean_name
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')

# Label variants in the localized Description block, keyed by lower-case label.
DESCRIPTION_LABELS = {
    'de': {
        'klasse': 'class', 'unterklasse': 'subclass',
        'gattung': 'type', 'familie': 'type', 'type': 'type',
        'fundort': 'found_in', 'fundorte': 'found_in',
        'lebensräume': 'habitats', 'lebensraum': 'habitats',
    },
    'en': {
        'class': 'class', 'subclass': 'subclass', 'type': 'type',
        'found in': 'found_in', 'habitats': 'habitats',
    },
    'fr': {
        'classe': 'class', 'sous-classe': 'subclass', 'type': 'type',
        'emplacement': 'found_in', 'habitat': 'habitats', 'habitats': 'habitats',
    },
}
DESCRIPTION_FIELDS = ('class', 'subclass', 'type', 'found_in', 'habitats')

# Same keys as exporters/export_items.py (ItemQuality enum in the client).
QUALITY_KEYS = {1: 'LEGENDARY', 2: 'RARE', 3: 'INCOMPARABLE',
                4: 'UNCOMMON', 5: 'COMMON'}


def localized(value):
    """A raw ``{language: text}`` block, cleaned; a missing language stays out."""
    if not isinstance(value, dict):
        return {}
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    result = {}
    for language in LANGUAGES:
        text = texts.get(language)
        if isinstance(text, str) and text.strip():
            text = clean_name(text, language)
            if text:
                result[language] = text
    return result


def parse_description(text, language):
    """One localized Description block as its five field values."""
    fields = {}
    labels = DESCRIPTION_LABELS.get(language, {})
    for line in str(text or '').split('\\n'):
        if ':' not in line:
            continue
        label, value = line.split(':', 1)
        label = label.replace('\xa0', ' ').strip().lower()
        value = value.strip()
        field = labels.get(label)
        if field and value:
            fields[field] = value
    return fields


def parse_elvish(value):
    """`Hobby_Birding_ElvishName` split into the Elvish line and its gloss."""
    name, gloss = {}, {}
    if not isinstance(value, dict):
        return name, gloss
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    for language in LANGUAGES:
        raw = texts.get(language)
        if not isinstance(raw, str) or not raw.strip():
            continue
        parts = raw.split('\\n', 1)
        elvish = clean_name(parts[0], language)
        if elvish:
            name[language] = elvish
        if len(parts) > 1:
            text = parts[1].replace('\xa0', ' ').strip()
            if text.startswith('(') and text.endswith(')'):
                text = text[1:-1].strip()
            if text:
                gloss[language] = text
    return name, gloss


def quality_enum(enums_path):
    if not enums_path or not Path(enums_path).is_file():
        return {}
    payload = json.loads(Path(enums_path).read_text(encoding='utf-8'))
    table = payload.get('ItemQuality') or {}
    result = {}
    for code, labels in table.items():
        try:
            number = int(code)
        except (TypeError, ValueError):
            continue
        if isinstance(labels, dict):
            value = {language: labels[language].strip()
                     for language in LANGUAGES
                     if isinstance(labels.get(language), str) and labels[language].strip()}
            if value:
                result[number] = value
    return result


def bird_type_enum(enums_path):
    """Literal client enum text for Hobby_Birding_BirdType (table 587203737)."""
    if not enums_path or not Path(enums_path).is_file():
        return {}
    payload = json.loads(Path(enums_path).read_text(encoding='utf-8'))
    table = payload.get('HobbyBirdType') or {}
    result = {}
    for code, labels in table.items():
        try:
            number = int(code)
        except (TypeError, ValueError):
            continue
        if isinstance(labels, dict):
            for language in ('en', 'de', 'fr'):
                value = labels.get(language)
                if isinstance(value, str) and value.strip():
                    result[number] = value.strip()
                    break
    return result


def area_key_lookup(catalogue_path):
    """English area label -> area_tree key, from the built catalogue."""
    if not catalogue_path or not Path(catalogue_path).is_file():
        return {}
    payload = json.loads(Path(catalogue_path).read_text(encoding='utf-8'))
    found = {}
    for entry in payload.get('area_tree') or []:
        labels = entry.get('labels') or {}
        english = labels.get('en')
        if english and entry.get('key'):
            found[english] = entry['key']
    return found


def hobby_data(hobbies_path, catalogue_path):
    """Hobby metadata, per-item profile rows and the catalogue area keys."""
    hobbies, sources = {}, {}
    if hobbies_path and Path(hobbies_path).is_file():
        payload = json.loads(Path(hobbies_path).read_text(encoding='utf-8'))
        for ident, entry in (payload.get('hobbies') or {}).items():
            key = entry.get('key')
            if key:
                hobbies[key] = {'id': ident, 'name': entry.get('name')}
        sources = payload.get('item_sources') or {}
    return hobbies, sources, area_key_lookup(catalogue_path)


def bird_record(ident, row, quality_labels, type_labels, hobbies, sources, area_keys):
    properties = row.get('properties') or {}
    bird_type = properties.get('Hobby_Birding_BirdType')
    if not isinstance(bird_type, int) or bird_type <= 0:
        return None

    name = localized(properties.get('Name'))
    raw_description = properties.get('Description')
    description = {}
    structured = {field: {} for field in DESCRIPTION_FIELDS}
    if isinstance(raw_description, dict):
        texts = raw_description.get('texts') if isinstance(raw_description.get('texts'), dict) else {}
        for language in LANGUAGES:
            text = texts.get(language)
            if not isinstance(text, str) or not text.strip():
                continue
            description[language] = text.replace('\\n', '\n').strip()
            for field, value in parse_description(text, language).items():
                structured[field][language] = value

    entry = {'id': ident, 'item_id': ident, 'name': name}
    if description:
        entry['description'] = description
    for field in DESCRIPTION_FIELDS:
        if structured[field]:
            entry[field] = structured[field]

    elvish_name, elvish_gloss = parse_elvish(properties.get('Hobby_Birding_ElvishName'))
    if elvish_name:
        entry['elvish_name'] = elvish_name
    if elvish_gloss:
        entry['elvish_gloss'] = elvish_gloss

    quality_code = properties.get('Item_Quality')
    if isinstance(quality_code, int):
        quality = {'code': quality_code}
        if quality_code in QUALITY_KEYS:
            quality['key'] = QUALITY_KEYS[quality_code]
        if quality_code in quality_labels:
            quality['label'] = quality_labels[quality_code]
        entry['quality'] = quality

    entry['bird_type'] = bird_type
    if bird_type in type_labels:
        entry['bird_type_label'] = type_labels[bird_type]
    bird_call = properties.get('Hobby_Birding_BirdCall')
    if isinstance(bird_call, int):
        entry['bird_call'] = bird_call

    icon = properties.get('Hobby_Reward_Icon')
    if not isinstance(icon, int):
        icon = properties.get('Icon_Layer_ImageDID')
    if isinstance(icon, int) and icon:
        entry['icon'] = icon
    large = properties.get('Hobby_Reward_Icon_Large')
    if isinstance(large, int) and large:
        entry['icon_large'] = large
    background = properties.get('Icon_Layer_BackgroundDID')
    if isinstance(background, int) and background:
        entry['icon_background'] = background

    source = sources.get(ident) or {}
    regions = source.get('regions') or []
    hobby_keys = []
    areas = []
    seen = set()
    for region in regions:
        if not isinstance(region, dict):
            continue
        key = region.get('hobby')
        if key and key not in hobby_keys:
            hobby_keys.append(key)
        window = (region.get('area'), region.get('min'), region.get('max'),
                  region.get('weight'))
        if window in seen:
            continue
        seen.add(window)
        area = {
            'area_id': region.get('area'),
            'names': region.get('names'),
            'min_proficiency': region.get('min'),
            'max_proficiency': region.get('max'),
            'weight': region.get('weight'),
        }
        catalogue_area = region.get('catalogue_area')
        if catalogue_area:
            area['catalogue_area'] = catalogue_area
            area_key = area_keys.get((catalogue_area or {}).get('en') or '')
            if area_key:
                area['area_key'] = area_key
        areas.append(area)
    if len(hobby_keys) == 1:
        entry['hobby'] = hobby_keys[0]
        hobby = hobbies.get(hobby_keys[0])
        if hobby:
            entry['hobby_id'] = hobby['id']
    if areas:
        entry['areas'] = areas
    return entry


def sources(*paths):
    out = {}
    for path in paths:
        if path is None:
            continue
        path = Path(path)
        if path.is_file():
            out[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def build(source, items_path=None, hobbies_path=None, catalogue_path=None, enums_path=None):
    payload = json.loads(Path(source).read_text(encoding='utf-8'))
    quality_labels = quality_enum(enums_path)
    type_labels = bird_type_enum(enums_path)
    hobbies, item_sources, area_keys = hobby_data(hobbies_path, catalogue_path)
    items = set()
    if items_path and Path(items_path).is_file():
        items = set((json.loads(Path(items_path).read_text(encoding='utf-8')).get('items') or {}))

    birds = {}
    for ident, row in sorted((payload.get('items') or {}).items()):
        record = bird_record(ident, row, quality_labels, type_labels, hobbies,
                             item_sources, area_keys)
        if record is not None:
            birds[ident] = record

    def count(predicate):
        return sum(1 for row in birds.values() if predicate(row))

    quality_counts = {}
    for row in birds.values():
        key = (row.get('quality') or {}).get('key') or 'UNKNOWN'
        quality_counts[key] = quality_counts.get(key, 0) + 1

    return {
        'schema': SCHEMA,
        'generator_version': __version__,
        'kind': 'birds',
        'count': len(birds),
        'sources': sources(source, items_path, hobbies_path, catalogue_path, enums_path),
        'counts': {
            'birds': len(birds),
            'with_name': count(lambda row: len(row.get('name') or {}) == 3),
            'with_elvish_name': count(lambda row: 'elvish_name' in row),
            'with_bird_type': count(lambda row: 'bird_type' in row),
            'with_bird_type_label': count(lambda row: 'bird_type_label' in row),
            'with_bird_call': count(lambda row: 'bird_call' in row),
            'with_quality': count(lambda row: 'quality' in row),
            'with_hobby': count(lambda row: 'hobby' in row),
            'with_areas': count(lambda row: bool(row.get('areas'))),
            'items_in_catalogue': sum(1 for ident in birds if ident in items),
            'items_checked': bool(items),
            'areas_matched': sum(1 for row in birds.values()
                                 for area in row.get('areas') or []
                                 if area.get('area_key')),
            'quality_counts': quality_counts,
        },
        'birds': birds,
    }


def main():
    cache = Path.home() / '.cache/llb-catalogue'
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path, required=True,
                        help='hobbies-raw.json from exporters/export_hobbies.py')
    parser.add_argument('--items', type=Path, default=cache / 'items.json')
    parser.add_argument('--hobbies', type=Path, default=cache / 'hobbies.json')
    parser.add_argument('--catalogue', type=Path, default=cache / 'catalogue.json')
    parser.add_argument('--enums', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/enums/enum-names.json')
    parser.add_argument('--output', type=Path, default=cache / 'birds.json')
    args = parser.parse_args()
    result = build(args.source, args.items, args.hobbies, args.catalogue, args.enums)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n',
                           encoding='utf-8', newline='\n')
    print('birds: %(birds)d, %(with_areas)d with areas, %(items_in_catalogue)d in items, '
          '%(areas_matched)d area links matched' % result['counts'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
