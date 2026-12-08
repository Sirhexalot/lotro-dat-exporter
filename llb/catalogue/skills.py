"""Stage 2 for skills: names, descriptions, icons and categories.

The skill entity itself (details, attacks) is a later stage; this module keeps
what class, trait and travel pages need, plus the effect ids the skill applies
(the user/critical/toggle lists and the four attack hooks).

    python3 -m llb.catalogue.skills \
        --source ../lotro-data/skills-raw.json --output ../lotro-data/skills.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
TRAVEL_CATEGORY = 102
MOUNT_CATEGORY = 88
PET_CATEGORY = 145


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


def fix_name(text):
    """Strip only a trailing [...] mark, like StringUtils.fixName."""
    if not text:
        return text
    index = text.rfind('[')
    if index != -1 and text.endswith(']'):
        return text[:index].strip()
    return text


def localized(value):
    if not isinstance(value, dict):
        return {lang: None for lang in LANGUAGES}
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    default = value.get('value')
    return {lang: (texts.get(lang) or default or '').replace('\\n', '\n')
            .strip(' \t\r\n') or None
            for lang in LANGUAGES}


def enum_names(enums, name, code):
    entry = (enums.get(name) or {}).get(str(code)) or {}
    return {lang: remove_marks(entry.get(lang)) for lang in LANGUAGES}


def travel_link(props):
    for key in ('Skill_TravelLinkToCheckFor', 'Skill_TravelLinkToUse'):
        value = props.get(key)
        if value:
            return int(value)
    return None


EFFECT_LISTS = ('Skill_UserEffectList', 'Skill_CriticalEffectList',
                'Skill_Toggle_Effect_List', 'Skill_Toggle_User_Effect_List')
HOOK_LISTS = ('Skill_AttackHook_TargetEffectList',
              'Skill_AttackHook_CriticalTargetEffectList',
              'Skill_AttackHook_PositionalTargetEffectList',
              'Skill_AttackHook_SuperCriticalTargetEffectList')


EFFECT_KEYS = ('Skill_Effect', 'Skill_Toggle_Effect')


def _entry_effect(entry):
    if not isinstance(entry, dict):
        return None
    for key in EFFECT_KEYS:
        if entry.get(key):
            return int(entry[key])
    return None


def effect_ids(props):
    """Every effect a skill applies, from its own lists and its attack hooks."""
    found = set()
    for key in EFFECT_LISTS:
        for entry in props.get(key) or []:
            effect = _entry_effect(entry)
            if effect:
                found.add(effect)
    for hook in props.get('Skill_AttackHookList') or []:
        if not isinstance(hook, dict):
            continue
        for key in HOOK_LISTS:
            for entry in hook.get(key) or []:
                effect = _entry_effect(entry)
                if effect:
                    found.add(effect)
    return sorted(found)


def build(source, enums_path, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))['skills']
    enums = json.loads(Path(enums_path).read_text(encoding='utf-8'))
    skills = []
    for ident, row in raw.items():
        props = row.get('properties') or {}
        name = {lang: fix_name(text) or '' for lang, text in
                localized(props.get('Skill_Name')).items()}
        category = props.get('Skill_Category')
        if category is not None and category <= 0:
            category = None
        link = travel_link(props)
        if link is not None or category == TRAVEL_CATEGORY:
            kind = 'travel'
        elif category == MOUNT_CATEGORY:
            kind = 'mount'
        elif category == PET_CATEGORY:
            kind = 'pet'
        else:
            kind = 'skill'
        description_value = props.get('Skill_Desc')
        entry = {
            'id': int(ident, 16),
            'kind': kind,
            'name': name,
            'description': localized(description_value),
            'description_key': (description_value or {}).get('key')
            if isinstance(description_value, dict) else None,
            'icon': props.get('Skill_SmallIcon'),
            'category': category,
            'category_name': enum_names(enums, 'SkillCategory', category)
            if category is not None else None,
            'cooldown': props.get('Skill_SkillRecoveryTime'),
            'action_duration': props.get('Skill_ActionDurationContribution'),
            'harmful': bool(props.get('Skill_Harmful')),
        }
        effects = effect_ids(props)
        if effects:
            entry['effects'] = effects
        if link is not None:
            entry['travel_link'] = link
        skills.append(entry)
    skills.sort(key=lambda entry: entry['id'])
    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'skills', 'count': len(skills),
              'skills': skills}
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
    parser.add_argument('--source', type=Path, default=data / 'skills-raw.json')
    parser.add_argument('--enums', type=Path, default=data / 'enums/enum-names.json')
    parser.add_argument('--output', type=Path, default=data / 'skills.json')
    args = parser.parse_args()
    result = build(args.source, args.enums, args.output)
    print('skills: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
