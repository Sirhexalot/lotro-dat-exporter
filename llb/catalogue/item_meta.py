"""Stage 2 for item metadata: the client's item records as a neutral catalogue.

Reads the raw dump of `export_item_meta.py` and rebuilds the fields that LOTRO
Companion's `MainDatItemsLoader` derives for `items.xml`. The small lookup
tables (quality/damage/sturdiness keys, weapon and armour codes, slot masks,
class keys, essence class codes) live in `item_tables.json` with their Apache
2.0 provenance.

    python3 -m llb.catalogue.item_meta \
        --source ../lotro-data/items-raw.jsonl \
        --progressions ../lotro-data/progressions.json \
        --output ../lotro-data/items-meta.json
"""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
TABLES = Path(__file__).with_name('item_tables.json')
NEW_LEGENDARY_EXCEPTIONS = {1, 131072, 262144, 524288, 2097152, 4194304,
                            8388608, 16777216}


def remove_marks(text):
    """Drop [...] marks, the way LOTRO Companion cleans item names."""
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


def used_name(props, ident):
    """The client keeps items with an empty name; only a missing one is dropped."""
    raw = props.get('Name')
    if raw is None:
        return None
    name = remove_marks(localized(raw).get('en') or '')
    if ident == 1879465779:
        return name
    if props.get('Item_Class') is None:
        return None
    for marker in ('TBD', 'DNT', 'GNDN', 'Tester', 'Barter Test'):
        if marker in name:
            return None
    if 'Test of Will' in name:
        return name
    if name.startswith('Test '):
        return None
    return name


def equipment_category(props):
    """Item_EquipmentCategory is a bit field; the code is the bit position."""
    return bit_index(props.get('Item_EquipmentCategory') or 0)


def bit_index(value):
    if not value:
        return 0
    for index in range(1, 65):
        if value & (1 << (index - 1)):
            return index
    return 0


def essence_socket_type(props):
    """Socket types are bit sets; the type code is the bit position."""
    return bit_index(int(props.get('Item_Socket_Type') or 0))


def is_new_legendary(props):
    for slot in props.get('Item_Socket_Array') or []:
        socket_type = int(slot.get('Item_Socket_Type') or 0)
        if socket_type not in NEW_LEGENDARY_EXCEPTIONS:
            return True
    return False


def is_essence(props, tables):
    if props.get('Item_Class') != tables['essence_class']:
        return False
    return essence_socket_type(props) in tables['essence_socket_types']


def socketable_class(props, tables):
    """New item class for essences/traceries; -1 keeps the client's class."""
    codes = tables['essence_codes']
    name = localized(props.get('Name')).get('en') or ''
    if 'Mordor - Essences' in name:
        return codes['box_of_essences']
    socket_type = essence_socket_type(props)
    if socket_type == 0:
        return codes['enhancement_rune']
    if socket_type == 3:
        return codes['heraldic_tracery']
    if socket_type == 4:
        return codes['word_of_power']
    if socket_type == 5:
        return codes['word_of_craft']
    if 6 <= socket_type <= 16 or socket_type == 21:
        return codes['word_of_mastery']
    return -1


def category(props, tables, weapon_type, armour_type):
    if weapon_type:
        if props.get('ItemAdvancement_Item') == 1:
            return 'LEGENDARY_WEAPON'
        if is_new_legendary(props):
            return 'LEGENDARY_WEAPON2'
        return 'WEAPON'
    if armour_type:
        return 'ARMOUR'
    if props.get('ItemAdvancement_Item') == 1:
        return 'LEGENDARY_ITEM'
    if is_new_legendary(props):
        return 'LEGENDARY_ITEM2'
    if props.get('WeenieType') == tables['carry_all_weenie']:
        return 'CARRY_ALL'
    if is_essence(props, tables):
        return 'ESSENCE'
    return 'ITEM'


def tier_of(props, tables):
    overlay = props.get('Icon_Layer_OverlayDID')
    if overlay is None:
        return None
    try:
        return tables['tier_overlays'].index(overlay) + 1
    except ValueError:
        return None


def essence_slots(props, tables, kind):
    """Essence slot setup as LOTRO Companion serialises it.

    All classic slots become a count; mixed setups become one letter per slot.
    New legendary items carry their sockets inside the legendary data instead.
    """
    if kind in ('LEGENDARY_WEAPON2', 'LEGENDARY_ITEM2'):
        return None
    slots = props.get('Item_Socket_Array') or []
    if not slots:
        return None
    types = [bit_index(int(slot.get('Item_Socket_Type') or 0)) for slot in slots]
    classic = tables['classic_socket']
    if all(value == classic for value in types):
        return str(len(types))
    keys = tables['socket_type_keys']
    return ''.join(keys.get(str(value), '?') for value in types)


def f32(value):
    """Round to the 32-bit float arithmetic of the client."""
    return struct.unpack('f', struct.pack('f', float(value)))[0]


def java_round(value):
    """Math.round(float): floor(x + 0.5) for positive values."""
    return int(value + 0.5) if value >= 0 else -int(-value + 0.5)


def java_float(value):
    """The shortest decimal that round-trips, formatted like Float.toString."""
    target = f32(value)
    if target == 0:
        return '0.0'
    sign = '-' if target < 0 else ''
    target = abs(target)
    digits = exponent = None
    for precision in range(0, 9):
        text = '%.*e' % (precision, target)
        if f32(float(text)) == target:
            mantissa, exponent_text = text.split('e')
            digits = mantissa.replace('.', '')
            exponent = int(exponent_text)
            break
    position = exponent + 1
    if -3 < exponent < 7:
        if position <= 0:
            text = '0.' + '0' * (-position) + digits
        elif position >= len(digits):
            text = digits + '0' * (position - len(digits)) + '.0'
        else:
            text = digits[:position] + '.' + digits[position:]
        return sign + text
    fraction = digits[1:] or '0'
    return '%s%s.%sE%d' % (sign, digits[0], fraction, exponent)


def weapon_dps(props, level, tables, dps_tables):
    """Combat_DPS_LUT value at the quality/level, else the stored base DPS."""
    table_id = props.get('Combat_DPS_LUT')
    table = dps_tables.get('%08X' % int(table_id)) if table_id else None
    if table is not None:
        table_props = table.get('properties') or {}
        level_for_dps = props.get('ItemAdvancement_CombatDPSLevel') or level
        base = table_props.get('Combat_BaseDPSArray') or []
        quality = props.get('Item_Quality')
        factor = next((entry.get('Combat_DPSMod')
                       for entry in table_props.get('Combat_QualityModArray') or []
                       if entry.get('Combat_Quality') == quality), None)
        if level_for_dps and 1 <= level_for_dps <= len(base) and factor is not None:
            return f32(f32(base[level_for_dps - 1]) * f32(factor))
    base_dps = props.get('Combat_BaseDPS')
    return f32(base_dps) if base_dps else None


def binding(props):
    if props.get('Inventory_BindOnAcquire') == 1:
        if props.get('Inventory_BindToAccount') == 1:
            return 'BOUND_TO_ACCOUNT_ON_ACQUIRE'
        return 'BIND_ON_ACQUIRE'
    if props.get('Inventory_BindOnEquip') == 1:
        return 'BIND_ON_EQUIP'
    return None


def icon_name(props):
    image = props.get('Icon_Layer_ImageDID')
    background = props.get('Icon_Layer_BackgroundDID')
    shadow = props.get('Icon_Layer_ShadowDID')
    underlay = props.get('Icon_Layer_UnderlayDID')
    if image is None and background is None and shadow is None and underlay is None:
        return None
    name = '%s-%s' % (image if image is not None else 0,
                      background if background is not None else 0)
    if shadow or underlay:
        name += '-%s' % (shadow if shadow is not None else 0)
        if shadow != underlay and underlay:
            name += '-%s' % underlay
    return name


def progression_value(points, x):
    """Linear interpolation, clamped to the ends (client progressions)."""
    if not points:
        return None
    if x <= points[0][0]:
        return points[0][1]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x1 == x0:
            continue
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return points[-1][1]


def item_level(props, tables, progressions, legendary):
    level = props.get('Item_Level')
    min_scaled = props.get('ItemMunging_MinMungeLevel')
    if level is None or min_scaled is None:
        return level
    if level >= min_scaled or legendary:
        return level
    progression = props.get('ItemMunging_ItemLevelOverrideProgression')
    if progression:
        value = progression_value(progressions.get('%08X' % int(progression)), min_scaled)
        if value is not None:
            return int(value)
    return min_scaled


def munging_spec(props, tables):
    """The scaling specification Companion writes into `items.xml`.

    `[property]#[min]-[max][:progression][;bonusLimit:bonusChance]`, built the way
    `MainDatItemsLoader.handleMunging` and `Munging.toString` do. Items without
    munging data have no scaling at all.
    """
    min_level = props.get('ItemMunging_MinMungeLevel')
    max_level = props.get('ItemMunging_MaxMungeLevel')
    progression = props.get('ItemMunging_ItemLevelOverrideProgression')
    if not ((min_level and min_level > 0) or (max_level and max_level > 0)
            or progression is not None):
        return None
    if min_level is not None and min_level < 0 and max_level is not None and max_level < 0:
        return None
    name = tables.get('munging_properties', {}).get(
        str(props.get('ItemMunging_ItemLevelOverrideProperty')))
    spec = (name + '#') if name else ''
    if min_level is not None or max_level is not None:
        spec += ('' if min_level is None else str(min_level)) + '-' \
            + ('' if max_level is None else str(max_level))
    if progression is not None:
        spec += ':' + str(progression)
    limit = props.get('Item_iLevel_Bonus_Limit')
    chance = props.get('Item_iLevel_Bonus_Chance')
    if limit and limit > 0 and chance and chance > 0:
        spec += ';' + str(limit) + ':' + java_float(chance)
    return spec


def build(source, progressions_path, output, tables_path=TABLES, dps_tables_path=None,
          field_icons_path=None):
    tables = json.loads(Path(tables_path).read_text(encoding='utf-8'))
    dps_tables = {}
    if dps_tables_path and Path(dps_tables_path).is_file():
        dps_tables = json.loads(Path(dps_tables_path).read_text(encoding='utf-8'))['tables']
    field_icons = {}
    if field_icons_path and Path(field_icons_path).is_file():
        field_icons = json.loads(
            Path(field_icons_path).read_text(encoding='utf-8'))['icons']
    progressions = {}
    if progressions_path and Path(progressions_path).is_file():
        data = json.loads(Path(progressions_path).read_text(encoding='utf-8'))
        progressions = data.get('progressions') or {}
    items = []
    for line in Path(source).read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        props = row.get('properties') or {}
        ident = int(row['id'], 16)
        name = used_name(props, ident)
        if name is None:
            continue
        category_code = equipment_category(props)
        weapon_type = tables['weapon_types'].get(str(category_code))
        armour_type = tables['armour_types'].get(str(category_code))
        item_class = props.get('Item_Class')
        if item_class == tables['essence_class']:
            new_class = socketable_class(props, tables)
            if new_class >= 0:
                item_class = new_class
        kind = category(props, tables, weapon_type, armour_type)
        legendary = kind in ('LEGENDARY_WEAPON', 'LEGENDARY_WEAPON2',
                             'LEGENDARY_ITEM', 'LEGENDARY_ITEM2')
        level = item_level(props, tables, progressions, legendary)
        if kind == 'ESSENCE':
            # Essences may have a fixed minimum item level.
            min_gem_level = props.get('Item_Socket_GemMinLevel')
            if min_gem_level and (level is None or min_gem_level > level):
                level = min_gem_level
        entry = {
            'id': ident,
            'name': {lang: remove_marks(text) or ''
                     for lang, text in localized(props.get('Name')).items()},
            'class': item_class,
            'category': kind,
            'quality': tables['quality'].get(str(props.get('Item_Quality'))),
            'item_level': level,
            'min_level': props.get('Usage_MinLevel'),
            'max_level': props.get('Usage_MaxLevel'),
            'slot': tables['allowed_slots'].get(str(props.get('Inventory_CompatibleSlot'))),
            'equipment_category': category_code or None,
            'weapon_type': weapon_type,
            'armour_type': armour_type,
            'binding': binding(props),
            'unique': props.get('Inventory_Unique') == 1,
            'durability': props.get('Item_MaxStructurePoints'),
            'sturdiness': tables['sturdiness'].get(str(props.get('Item_DurabilityEnum'))),
            'icon': icon_name(props) or (
                str(field_icons['%08X' % ident]) if '%08X' % ident in field_icons else None),
            'armour_value': props.get('Item_Armor_Value'),
            'essence_slots': essence_slots(props, tables, kind),
            'tier': tier_of(props, tables),
            'property_set': props.get('Item_PropertySet'),
        }
        if weapon_type:
            entry['damage_type'] = tables['damage_type'].get(
                str(props.get('Combat_DamageType')))
            code = props.get('Combat_DamageType')
            if code is not None and entry['damage_type']:
                entry['damage_type_code'] = code
            variance = props.get('Combat_DamageVariance') or 0.0
            speed = props.get('Combat_WeaponSpeed') or 1
            dps = weapon_dps(props, level, tables, dps_tables)
            if dps:
                maximum = f32(f32(f32(2 * dps) / f32(2 - variance)) * f32(speed))
                minimum = f32(maximum * f32(1 - variance))
                entry['dps'] = dps
                entry['dps_text'] = java_float(dps)
                entry['max_damage'] = java_round(maximum)
                entry['min_damage'] = java_round(minimum)
        classes = props.get('Usage_RequiredClassList') or []
        keys = [tables['class_keys'].get(str(code)) for code in classes]
        keys = [key for key in keys if key]
        if keys:
            entry['required_class'] = ';'.join(keys)
        elif props.get('Item_Class') == tables['essence_class']:
            key = tables['tracery_class_by_socket'].get(
                str(essence_socket_type(props)))
            if key:
                entry['required_class'] = key
        races = props.get('Usage_RequiredRaces') or []
        race_keys = [tables['race_keys'].get(str(code)) for code in races]
        race_keys = [key for key in race_keys if key]
        if race_keys:
            entry['required_race'] = ';'.join(race_keys)
        faction = props.get('Usage_RequiredFaction') or {}
        faction_id = faction.get('Usage_RequiredFaction_DataID')
        faction_tier = faction.get('Usage_RequiredFaction_Tier')
        if faction_id and faction_tier:
            entry['required_faction'] = '%d;%d' % (faction_id, faction_tier)
        glory = props.get('Usage_MinGloryRank')
        if glory and glory > 0:
            entry['required_glory_rank'] = glory
        effect = props.get('Usage_RequiredEffect')
        if effect and effect > 0:
            entry['required_effect'] = effect
        trait = props.get('Usage_RequiredTrait')
        if trait and trait > 0:
            entry['required_trait'] = trait
        profession = props.get('Usage_RequiredCraftProfession')
        tier = props.get('Usage_RequiredCraftTier') or props.get('Usage_RequiredCraftProficiency')
        if profession:
            if tier:
                entry['required_profession'] = '%d;%d' % (profession, tier)
            else:
                entry['required_profession'] = str(profession)
        munging = munging_spec(props, tables)
        if munging is not None:
            entry['scaling'] = True
            entry['scaling_spec'] = munging
        items.append(entry)
    items.sort(key=lambda entry: entry['id'])
    result = {'schema': SCHEMA, 'kind': 'item-meta', 'count': len(items),
              'tables_source': tables.get('source'), 'items': items}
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
    parser.add_argument('--source', type=Path, default=data / 'items-raw.jsonl')
    parser.add_argument('--progressions', type=Path, default=data / 'progressions.json')
    parser.add_argument('--output', type=Path, default=data / 'items-meta.json')
    parser.add_argument('--dps-tables', type=Path, default=data / 'dps-tables.json')
    parser.add_argument('--field-icons', type=Path, default=data / 'field-icons.json')
    args = parser.parse_args()
    result = build(args.source, args.progressions, args.output,
                   dps_tables_path=args.dps_tables, field_icons_path=args.field_icons)
    print('items: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
