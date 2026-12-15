"""Stage 2 for traits and trait trees: neutral catalogue files.

Reads the raw dump of `export_traits.py` and writes `traits.json` and
`trait-trees.json`. Names, descriptions and tooltips are the client's texts in
every installed language. The trait keys and the disabled branches come from
`trait_tables.json` (LOTRO Companion, Apache 2.0).

Skill, effect and stat details of a trait are kept as ids; their names belong
to the skill/effect entities.

    python3 -m llb.catalogue.traits \
        --source ../lotro-data/traits-raw.json \
        --enums ../lotro-data/enums/enum-names.json \
        --traits ../lotro-data/traits.json \
        --trees ../lotro-data/trait-trees.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
TABLES = Path(__file__).with_name('trait_tables.json')


def localized(value):
    """LocalizedString -> {lang: text}, falling back to the default value."""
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


def prerequisites(value):
    """Nested Trait_Prerequisites_Logic arrays -> nested operator lists."""
    if not isinstance(value, list):
        return [int(value)]
    return [prerequisites(child) if isinstance(child, list) else int(child)
            for child in value]


def remove_marks(text):
    """Drop [...] marks, the way LOTRO Companion cleans trait names."""
    if text is None or '[' not in text:
        return text
    while True:
        start = text.find('[')
        if start == -1:
            return text
        end = text.find(']', start + 1)
        text = text[:start] if end == -1 else text[:start] + text[end + 1:]
        text = text.strip()


def build_traits(raw, tables, enums, skill_names=None, effect_names=None):
    names = raw.get('property_names') or {}
    virtues = raw.get('virtues') or {}
    traits = []
    for ident, row in raw['traits'].items():
        props = row.get('properties') or {}
        name = localized(props.get('Trait_Name'))
        if not name.get('en'):
            continue
        name = {lang: remove_marks(text) for lang, text in name.items()}
        max_rank = props.get('Trait_Virtue_Maximum_Rank')
        tier_property_id = virtues.get(str(int(ident, 16)))
        rank_overlay = props.get('Trait_Rank_Overlay_Progression')
        entry = {
            'id': int(ident, 16),
            'name': name,
            'description': localized(props.get('Trait_Description')),
            'tooltip': localized(props.get('Trait_Tooltip')),
            'icon': props.get('Trait_Icon') or 0,
            'static_icon_overlay': props.get('Trait_Static_Icon_Overlay') or None,
            'rank_overlay_progression': rank_overlay if rank_overlay else None,
            'point_cost_progression': props.get('Trait_PointBasedTrait_PointCostProgression') or None,
            'min_level': props.get('Trait_Minimum_Level') or 1,
            'tiers': max_rank if (max_rank or 0) > 1 else None,
            'tier_property': names.get(str(tier_property_id)) if tier_property_id else None,
            'category': props.get('Trait_Category') or None,
            'nature': props.get('Trait_Nature'),
            'sub_category': props.get('Trait_Sub_Category') or None,
            'cosmetic': bool(props.get('Trait_Cosmetic')),
            'groups': [{'code': code, 'name': enum_names(enums, 'TraitGroup', code).get('en')}
                       for code in props.get('Trait_Groups') or []],
            'skills': [],
            'effects': [],
            'effect_generators': [],
        }
        if tier_property_id:
            entry['virtue_property_id'] = tier_property_id
        def skill_row(skill, rank):
            row = {'id': int(skill), 'rank': rank}
            name = (skill_names or {}).get(str(int(skill)))
            if name:
                row['name'] = name
            return row

        def effect_row(effect, rank):
            row = {'id': int(effect), 'rank': rank}
            name = (effect_names or {}).get(str(int(effect)))
            if name:
                row['name'] = name
            return row

        for skill in props.get('Trait_Skill_Array') or []:
            entry['skills'].append(skill_row(skill, 0))
        for group in props.get('Trait_EffectSkill_AtRankSkillsAcquired_Array') or []:
            rank = group.get('Trait_EffectSkill_SkillAcquired_Rank') or 0
            for skill in group.get('Trait_EffectSkill_SkillAcquired_Array') or []:
                entry['skills'].append(skill_row(skill, int(rank)))
        for group in props.get('Trait_EffectSkill_AtRankEffects_Array') or []:
            rank = group.get('Trait_EffectSkill_AtRankEffects_Rank') or 1
            for effect in group.get('Trait_EffectSkill_Effect_Array') or []:
                if not effect:
                    continue
                entry['effects'].append(effect_row(effect, int(rank)))
        for key in ('EffectGenerator_TraitEffectList',
                    'EffectGenerator_Virtue_PassiveEffectList'):
            for generator in props.get(key) or []:
                effect_id = generator.get('EffectGenerator_EffectID')
                row = {'id': effect_id,
                       'spellcraft': generator.get('EffectGenerator_EffectSpellcraft', 0.0)}
                name = (effect_names or {}).get(str(int(effect_id))) if effect_id else None
                if name:
                    row['name'] = name
                entry['effect_generators'].append(row)
        if props.get('Trait_Prerequisites_Logic') is not None:
            entry['prerequisites'] = prerequisites(props['Trait_Prerequisites_Logic'])
        key = tables['keys'].get(str(entry['id']))
        if key:
            entry['key'] = key
        traits.append(entry)
    traits.sort(key=lambda entry: entry['id'])
    return traits


def build_trees(raw, tables, enums):
    cells = enums.get('TraitTreeCell') or {}
    disabled = set(tables['disabled_branches'])
    main_nature = int(tables['main_trait_nature'])
    class_natures = set(tables['class_natures'])
    trees = []
    by_code = {}
    for nature, tree_ids in raw['natures'].items():
        nature_trees = []
        for ident in tree_ids:
            row = raw['trees'][ident]
            props = row.get('properties') or {}
            type_code = props.get('Trait_TraitTree_TreeType')
            descriptions = {}
            for entry in props.get('Trait_TraitTree_BranchDescriptionArray') or []:
                descriptions[entry.get('Trait_TraitTree_Branch')] = localized(
                    entry.get('Trait_TraitTree_Description'))
            branches = {}
            order = []
            for entry in props.get('Trait_TraitTree_SpecializationsArray') or []:
                code = entry.get('Trait_TraitTree_SpecializationBranch')
                branches[code] = {
                    'code': code,
                    'name': enum_names(enums, 'TraitTreeBranchType', code),
                    'description': descriptions.get(code),
                    'enabled': code not in disabled,
                    'main_trait': None,
                    'progression': progression_steps(
                        raw, entry.get('Trait_TraitTree_SpecializationProgression')),
                    'cells': [],
                }
                order.append(code)
            trait_array = props.get('Trait_TraitTree_TraitArray') or []
            for trait in trait_array:
                code = trait.get('Trait_TraitTree_Branch')
                if code is None:
                    continue
                if code not in branches:
                    # Branches created from trait entries keep the default enabled state.
                    branches[code] = {
                        'code': code,
                        'name': enum_names(enums, 'TraitTreeBranchType', code),
                        'description': descriptions.get(code),
                        'enabled': True,
                        'main_trait': None,
                        'progression': [],
                        'cells': [],
                    }
                    order.append(code)
                trait_id = trait.get('Trait_TraitTree_Trait')
                location = trait.get('Trait_TraitTree_TraitLocation')
                dependencies = []
                for dependency in trait.get('Trait_TraitTree_TraitDependencyArray') or []:
                    dep_location = dependency.get('Trait_TraitTree_TraitDependency')
                    dependencies.append({
                        'cell': (cells.get(str(dep_location)) or {}).get('en') or 'Undef',
                        'rank': dependency.get('Trait_TraitTree_TraitDependencyRank'),
                    })
                branches[code]['cells'].append({
                    'id': (cells.get(str(location)) or {}).get('en') or 'Undef',
                    'trait': int(trait_id),
                    'dependencies': dependencies,
                })
            tree = {
                'id': int(ident, 16),
                'type_code': type_code,
                'type': enum_names(enums, 'TraitTreeType', type_code),
                'branches': [branches[code] for code in order],
            }
            for branch in tree['branches']:
                branch['cells'].sort(key=lambda cell: cell['id'])
                if int(nature) in class_natures:
                    by_code[branch['code']] = branch
            nature_trees.append(tree)
            trees.append(tree)
        if int(nature) == main_nature:
            # LOTRO Companion shares branch objects by code, so the main traits
            # of the mount trees also land on the class trees that came before.
            for tree in nature_trees:
                row = raw['trees']['%08X' % tree['id']]
                for trait in (row.get('properties') or {}).get('Trait_TraitTree_TraitArray') or []:
                    code = trait.get('Trait_TraitTree_Branch')
                    branch = by_code.get(code)
                    if branch is not None:
                        branch['main_trait'] = int(trait.get('Trait_TraitTree_Trait'))
    return trees


def progression_steps(raw, progression_id):
    if not progression_id:
        return []
    row = raw['progressions'].get('%08X' % int(progression_id))
    if row is None:
        return []
    steps = []
    for entry in (row.get('properties') or {}).get('SparseDIDProgression_Array') or []:
        steps.append({'points': int(entry.get('SparseDIDProgressionEntry_Key')),
                      'trait': int(entry.get('SparseDIDProgressionEntry_DID'))})
    return steps


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.new')
    temp.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(path)


def load_names(path, key):
    if not path or not Path(path).is_file():
        return {}
    return {str(entry['id']): entry.get('name')
            for entry in json.loads(Path(path).read_text(encoding='utf-8'))[key]}


def build(source, enums_path, traits_out, trees_out, tables_path=TABLES,
          skills_path=None, effects_path=None):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    tables = json.loads(Path(tables_path).read_text(encoding='utf-8'))
    enums = json.loads(Path(enums_path).read_text(encoding='utf-8'))
    traits = build_traits(raw, tables, enums, load_names(skills_path, 'skills'),
                          load_names(effects_path, 'effects'))
    trees = build_trees(raw, tables, enums)
    write(traits_out, {
        'schema': SCHEMA,
        'kind': 'traits',
        'tables_source': tables.get('source'),
        'count': len(traits),
        'traits': traits,
    })
    write(trees_out, {
        'schema': SCHEMA,
        'kind': 'trait-trees',
        'count': len(trees),
        'trees': trees,
    })
    return {'traits': len(traits), 'trees': len(trees)}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--source', type=Path, default=data / 'traits-raw.json')
    parser.add_argument('--enums', type=Path, default=data / 'enums/enum-names.json')
    parser.add_argument('--traits', type=Path, default=data / 'traits.json')
    parser.add_argument('--trees', type=Path, default=data / 'trait-trees.json')
    parser.add_argument('--skills', type=Path, default=data / 'skills.json')
    parser.add_argument('--effects', type=Path, default=data / 'effects.json')
    args = parser.parse_args()
    counts = build(args.source, args.enums, args.traits, args.trees,
                   skills_path=args.skills, effects_path=args.effects)
    print('traits: %(traits)d, trees: %(trees)d' % counts)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
