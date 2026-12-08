"""Class definitions and the derived item enums from the client.

Reads the raw class records (`export_classes.py`), the trait records for the
proficiencies, the trait-tree natures, the client enums and the weapon/armour
code tables. Writes `classes.json` and `class-enums.json` (armour type, weapon
type, damage type with their localized names).

    python3 -m llb.catalogue.classes \
        --source ../lotro-data/classes-raw.json --output ../lotro-data/classes.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
TABLES = Path(__file__).with_name('item_tables.json')
TRAIT_TABLES = Path(__file__).with_name('trait_tables.json')
ALLOWED_EQUIPMENT = 268436124      # Inventory_AllowedEquipmentCategories
ALLOW_SECONDARY_WEAPON = 268439425  # Inventory_AllowSecondaryWeapon
MITIGATION_ARMOUR = {12: 'LIGHT', 13: 'MEDIUM', 14: 'HEAVY'}
# The client's item bindings name these classes too. They have no class record
# (no trait tree, no skills), so they are listed separately instead of being
# invented as playable classes.
MONSTER_CLASSES = ('Blackarrow', 'Defiler', 'Reaver', 'Sorceress', 'Stalker',
                   'Warleader', 'Weaver')
DEFAULT_MITIGATION_ARMOUR = {'Burglar': 'MEDIUM', 'Captain': 'HEAVY',
                             'Champion': 'HEAVY', 'Guardian': 'HEAVY',
                             'Hunter': 'MEDIUM', 'Lore-master': 'LIGHT',
                             'Minstrel': 'LIGHT'}
# Derived armour codes: the sub-enum codes of MainDatEnumsLoader.
ARMOUR_CODES = [('HEAVY', 2, 10), ('MEDIUM', 1, 9), ('LIGHT', 0, 18),
                ('WARDEN_SHIELD', 5, 40), ('HEAVY_SHIELD', 4, 11), ('SHIELD', 3, 17)]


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


def bit_codes(value):
    """Bit positions (1-based) of a bit field."""
    if not value:
        return []
    return [index for index in range(1, 65) if value & (1 << (index - 1))]


def dedupe(entries):
    """Keep the first occurrence of each (level, id) pair, like the loader."""
    seen, out = set(), []
    for level, ident in entries:
        key = (level, ident)
        if key in seen:
            continue
        seen.add(key)
        out.append({'id': int(ident), 'level': level})
    return out


def class_key(code, tables):
    return tables['class_keys'].get(str(code))


def add_typed(target, kind, code, level):
    for entry in target:
        if entry['type'] == kind:
            return
    target.append({'type': kind, 'level': level})


def skill_entries(props, skill_names):
    """Class skills with their names, joined from the skill catalogue."""
    rows = []
    for entry in props.get('AdvTable_AvailableSkillEntryList') or []:
        ident = entry.get('AdvTable_Skill')
        if not ident:
            continue
        row = {'id': int(ident), 'level': entry.get('AdvTable_Level')}
        name = (skill_names or {}).get(str(int(ident)))
        if name:
            row['name'] = name
        rows.append(row)
    return rows


def build_class(ident, row, traits, tables, trees, enums, nature_by_key,
                skill_names=None):
    props = row.get('properties') or {}
    info = props.get('AdvTable_ClassInfo') or {}
    code = props.get('AdvTable_Class')
    key = class_key(code, tables)
    name = {lang: remove_marks(text)
            for lang, text in localized(info.get('AdvTable_ClassName')).items()}
    tag = None
    label = ((enums.get('CharacterClass') or {}).get(str(code)) or {}).get('en')
    if label and '[' in label and label.rstrip().endswith(']'):
        tag = label[label.rfind('[') + 1:-1].strip() or None
    description = localized(info.get('AdvTable_ClassDesc'))
    description_value = info.get('AdvTable_ClassDesc')
    weapons, armour = [], []
    min_dual = None
    for entry in props.get('AdvTable_ClassCharacteristic_List') or []:
        trait_id = entry.get('AdvTable_Trait_WC')
        level = entry.get('AdvTable_Trait_Level') or 0
        if not trait_id:
            continue
        trait = (traits.get('%08X' % int(trait_id)) or {}).get('properties') or {}
        categories = trait.get('Trait_Granted_Category')
        if categories:
            for wanted in bit_codes(categories):
                weapon_type = tables['weapon_types'].get(str(wanted))
                if weapon_type:
                    add_typed(weapons, weapon_type, wanted, level)
                armour_type = tables['armour_types'].get(str(wanted))
                if armour_type:
                    add_typed(armour, armour_type, wanted, level)
        for mod in trait.get('Mod_Array') or []:
            modified = mod.get('Mod_Modified')
            if modified == ALLOWED_EQUIPMENT and mod.get('Mod_Op') == 3:
                for wanted in bit_codes(mod.get('Inventory_AllowedEquipmentCategories')):
                    weapon_type = tables['weapon_types'].get(str(wanted))
                    if weapon_type:
                        add_typed(weapons, weapon_type, wanted, level)
                    armour_type = tables['armour_types'].get(str(wanted))
                    if armour_type:
                        add_typed(armour, armour_type, wanted, level)
            if modified == ALLOW_SECONDARY_WEAPON and (min_dual is None or level < min_dual):
                min_dual = level
    calc_type = props.get('AdvTable_ArmorDefense_Points_CalcType')
    mitigation = MITIGATION_ARMOUR.get(calc_type) if calc_type else None
    if mitigation is None:
        mitigation = DEFAULT_MITIGATION_ARMOUR.get(key)
    nature = nature_by_key.get(key)
    tree_ids = (trees.get('natures') or {}).get(str(nature)) or []
    return {
        'id': int(ident, 16),
        'code': code,
        'key': key,
        'name': name,
        'tag': tag,
        'abbreviation': {lang: remove_marks(text) for lang, text in
                         localized(info.get('AdvTable_AbbreviatedClassName')).items()},
        'description': description,
        'description_key': (description_value or {}).get('key')
        if isinstance(description_value, dict) else None,
        'icon': info.get('AdvTable_ClassIcon'),
        'small_icon': info.get('AdvTable_ClassSmallIcon'),
        'tactical_dps_stat_name': {lang: remove_marks(text) for lang, text in
                                   localized(props.get('AdvTable_TacticalDPSName')).items()},
        'trait_tree_id': int(tree_ids[0], 16) if tree_ids else None,
        'armour_type_for_mitigations': mitigation,
        'min_level_for_dual_wield': min_dual,
        'weapons': weapons,
        'armour': armour,
        'traits': dedupe([(entry.get('AdvTable_Trait_Level'), entry['AdvTable_Trait_WC'])
                          for entry in props.get('AdvTable_ClassCharacteristic_List') or []
                          if entry.get('AdvTable_Trait_WC')]),
        'skills': skill_entries(props, skill_names),
    }


def build_monster_classes(enums):
    """Monster-player classes named by items, with the enum's localized names."""
    entries = enums.get('CharacterClass') or {}
    names = {}
    for values in entries.values():
        english = (values or {}).get('en')
        if english in MONSTER_CLASSES and english not in names:
            names[english] = {language: (values or {}).get(language) or english
                              for language in LANGUAGES}
    return [{'key': key, 'name': names.get(key) or {language: key for language in LANGUAGES},
             'monster_play': True}
            for key in MONSTER_CLASSES]


def build_derived_enums(enums, tables):
    armour = []
    for key, code, equipment in ARMOUR_CODES:
        armour.append({'code': code, 'key': key,
                       'names': enum_names(enums, 'EquipmentCategory', equipment)})
    weapons = []
    for code, key in tables['weapon_types'].items():
        weapons.append({'code': int(code), 'key': key,
                        'names': enum_names(enums, 'EquipmentCategory', code)})
    damage = []
    for code in sorted(int(value) for value in (enums.get('DamageType') or {})):
        if code == 0:
            continue
        damage.append({'code': code,
                       'key': tables['damage_type'].get(str(code)),
                       'names': enum_names(enums, 'DamageType', code)})
    return {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'class-enums',
            'armour_type': armour, 'weapon_type': weapons, 'damage_type': damage}


def build(source, output, enums_path, traits_path, trees_path, tables_path=TABLES,
          trait_tables_path=TRAIT_TABLES, skills_path=None):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    enums = json.loads(Path(enums_path).read_text(encoding='utf-8'))
    traits = json.loads(Path(traits_path).read_text(encoding='utf-8'))['traits']
    trees = json.loads(Path(trees_path).read_text(encoding='utf-8'))
    tables = json.loads(Path(tables_path).read_text(encoding='utf-8'))
    trait_tables = json.loads(Path(trait_tables_path).read_text(encoding='utf-8'))
    nature_by_key = {key: int(nature) for key, nature
                     in (trait_tables.get('class_nature_by_key') or {}).items()}
    skill_names = {}
    if skills_path and Path(skills_path).is_file():
        skill_names = {str(entry['id']): entry.get('name')
                       for entry in json.loads(Path(skills_path).read_text(
                           encoding='utf-8'))['skills']}
    # Keep the client's directory order, the order classes.xml has.
    classes = [build_class(ident, row, traits, tables, trees, enums, nature_by_key,
                           skill_names)
               for ident, row in sorted(raw['classes'].items())]
    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'classes', 'count': len(classes),
              'classes': classes, 'monster_play': build_monster_classes(enums)}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(output)
    enum_output = output.with_name('class-enums.json')
    enum_output.write_text(json.dumps(build_derived_enums(enums, tables),
                                      ensure_ascii=False, separators=(',', ':')),
                           encoding='utf-8', newline='\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--source', type=Path, default=data / 'classes-raw.json')
    parser.add_argument('--enums', type=Path, default=data / 'enums/enum-names.json')
    parser.add_argument('--traits', type=Path, default=data / 'traits-raw.json')
    parser.add_argument('--trees', type=Path, default=data / 'traits-raw.json')
    parser.add_argument('--skills', type=Path, default=data / 'skills.json')
    parser.add_argument('--output', type=Path, default=data / 'classes.json')
    args = parser.parse_args()
    result = build(args.source, args.output, args.enums, args.traits, args.trees,
                   skills_path=args.skills)
    print('classes: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
