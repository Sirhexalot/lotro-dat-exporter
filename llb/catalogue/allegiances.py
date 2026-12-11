"""Stage 2 for allegiances: name, group, pledge level, deeds and travel skill.

The raw export holds the seven client records. This stage resolves what a page
shows: the group label from the client's AllegianceGroup enum, every deed from
the catalogue's own deed list and the travel skill from the catalogue skills.

A deed or skill the build does not know is counted and left out instead of
becoming a broken link. The pledge level is the client's
`Allegiance_MinimumLeveltoStart`; the advancement curve is not read (its data
is a table, not record properties), so no point thresholds are invented.

    python3 -m llb.catalogue.allegiances \
        --source ../lotro-data/allegiances-raw.json \
        --catalogue ~/.cache/llb-catalogue/catalogue.json \
        --skills ~/.cache/llb-catalogue/skills.json \
        --enums ../lotro-data/enums/enum-names.json \
        --output ~/.cache/llb-catalogue/allegiances.json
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


def build(raw, catalogue_path, skills_path, enums_path):
    payload = json.loads(Path(raw).read_text(encoding='utf-8'))
    deeds = {}
    if catalogue_path and Path(catalogue_path).is_file():
        catalogue = json.loads(Path(catalogue_path).read_text(encoding='utf-8'))
        for entry in catalogue.get('deeds', {}).get('en') or []:
            deeds[entry['id']] = entry.get('name')
    skills = {}
    if skills_path and Path(skills_path).is_file():
        for entry in json.loads(Path(skills_path).read_text(encoding='utf-8')).get('skills') or []:
            skills['%08X' % entry['id']] = entry.get('name')
    groups = {}
    if enums_path and Path(enums_path).is_file():
        groups = json.loads(Path(enums_path).read_text(encoding='utf-8')).get('AllegianceGroup') or {}

    entries, missing_deeds, missing_skills = {}, 0, 0
    for ident, row in sorted((payload.get('allegiances') or {}).items()):
        properties = row.get('properties') or {}
        name = localized(properties.get('Allegiance_Name'))
        if not name:
            continue
        entry = {'id': int(ident, 16), 'name': name}
        description = localized(properties.get('Allegiance_Description'))
        if description:
            entry['description'] = description
        code = properties.get('Allegiance_Groups')
        if isinstance(code, int):
            entry['group'] = {'code': code, 'name': groups.get(str(code))}
        if isinstance(properties.get('Allegiance_MinimumLeveltoStart'), int):
            entry['min_level'] = properties['Allegiance_MinimumLeveltoStart']
        for field, key in (('Allegiance_Image', 'icon'), ('Allegiance_Tab_Icon', 'tab_icon')):
            value = properties.get(field)
            if isinstance(value, int) and value:
                entry[key] = value
        deed_rows = []
        for value in properties.get('Allegiance_DeedList') or []:
            if not isinstance(value, int) or not value:
                continue
            deed_id = '%08X' % value
            if deed_id in deeds:
                deed_rows.append({'id': int(deed_id, 16), 'name': deeds[deed_id]})
            else:
                missing_deeds += 1
        if deed_rows:
            entry['deeds'] = deed_rows
        skill = properties.get('Allegiance_TravelSkill')
        if isinstance(skill, int) and skill:
            skill_id = '%08X' % skill
            if skill_id in skills:
                entry['travel_skill'] = {'id': int(skill_id, 16), 'name': skills[skill_id]}
            else:
                missing_skills += 1
        entries[ident] = entry

    return {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'allegiances',
            'count': len(entries), 'allegiances': entries,
            'counts': {'allegiances': len(entries),
                       'with_group': sum(1 for entry in entries.values() if entry.get('group')),
                       'with_deeds': sum(1 for entry in entries.values() if entry.get('deeds')),
                       'deeds': sum(len(entry.get('deeds') or []) for entry in entries.values()),
                       'with_travel_skill': sum(1 for entry in entries.values()
                                                if entry.get('travel_skill')),
                       'missing_deeds': missing_deeds,
                       'missing_skills': missing_skills}}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--catalogue', type=Path, default=None)
    parser.add_argument('--skills', type=Path, default=None)
    parser.add_argument('--enums', type=Path, default=None)
    parser.add_argument('--output', type=Path,
                        default=Path.home() / '.cache/llb-catalogue/allegiances.json')
    args = parser.parse_args()
    result = build(args.source, args.catalogue, args.skills, args.enums)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=0) + '\n',
                           encoding='utf-8', newline='\n')
    counts = result['counts']
    print('allegiances: %(allegiances)d, %(deeds)d deeds, %(with_travel_skill)d travel skills, '
          'missing %(missing_deeds)d/%(missing_skills)d' % counts)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
