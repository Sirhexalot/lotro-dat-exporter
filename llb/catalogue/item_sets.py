"""Stage 2 for item sets: definitions from the client's set records.

Reads the raw dump of `export_item_sets.py` and writes a neutral `item-sets.json`.
The filters match LOTRO Companion's loader: names containing "TBD" and PVP sets
(`Set_TraitSet_Class` 213) are dropped. Bonus stats are resolved through the
neutral `stats.json` (property id -> legacy key).

    python3 -m llb.catalogue.item_sets \
        --source ../lotro-data/sets-raw.jsonl --stats ../lotro-data/stats.json \
        --output ../lotro-data/item-sets.json
"""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
PVP_CLASS = 213
FIX_STATS = {
    'Combat_MitigationPercentage_Common': 'PHYSICAL_MITIGATION_PERCENTAGE',
    'Combat_Class_PhysicalMastery_Unified': 'PHYSICAL_MASTERY',
    'Combat_Class_TacticalMastery_Unified': 'TACTICAL_MASTERY',
}
REGEN_STATS = ('ICMR', 'ICPR', 'OCMR', 'OCPR')


def f32(value):
    return struct.unpack('f', struct.pack('f', float(value)))[0]


def java_float(value):
    """Shortest decimal that round-trips to the same 32-bit float."""
    from llb.catalogue.item_meta import java_float as formatter
    return formatter(value)


def override_key(override):
    """The label key LC writes; a null override becomes '-' (NO_DESCRIPTION)."""
    raw_texts = override.get('texts') or {}
    if override.get('value') is None and all(value is None
                                             for value in raw_texts.values()):
        return '-'
    return override.get('key') or override.get('value') or '-'


def has_override_text(override):
    """Only a non-empty override survives as a special effect."""
    return any(texts(override).values())


def persistent_value(mod):
    """ValueWriter text for non-numeric stats: a bit field becomes '(bit)'."""
    fixed = {'Mod_Modified', 'Mod_Op', 'Mod_Progression', 'Mod_ProgressionFloor',
             'Mod_ProgressionCeiling', 'Mod_DescriptionOverride', 'Mod_ModifierList',
             'Mod_ModifierOp'}
    values = [value for key, value in mod.items() if key not in fixed]
    if not values:
        return None
    raw = values[0]
    if isinstance(raw, int) and raw > 0 and (raw & (raw - 1)) == 0:
        return '(%d)' % (raw.bit_length() - 1)
    return str(raw)


def constant_value(mod, stat_name, stats_by_name):
    """The provider value: the mod field under the property name, scaled."""
    fixed = {'Mod_Modified', 'Mod_Op', 'Mod_Progression', 'Mod_ProgressionFloor',
             'Mod_ProgressionCeiling', 'Mod_DescriptionOverride', 'Mod_ModifierList',
             'Mod_ModifierOp'}
    values = [value for key, value in mod.items() if key not in fixed]
    if not values or not isinstance(values[0], (int, float)):
        return None
    value = f32(values[0])
    definition = stats_by_name.get(stat_name) or {}
    if definition.get('percentage'):
        value = f32(value * 100)
    if stat_name in REGEN_STATS:
        value = f32(value * 60)
    return value


def texts(value):
    if isinstance(value, dict) and 'texts' in value:
        raw = value.get('texts') or {}
        return {lang: (raw.get(lang) or raw.get('en') or '').replace('\\n', '\n')
                .strip(' \t\r\n') or None
                for lang in LANGUAGES}
    return {lang: None for lang in LANGUAGES}


def add_tracery_members(sets, items_path):
    """Tracerys join their set through Item_PropertySet (SocketablesManager)."""
    if not items_path or not Path(items_path).is_file():
        return
    by_id = {entry['id']: entry for entry in sets}
    items = json.loads(Path(items_path).read_text(encoding='utf-8'))['items']
    for item in sorted(items, key=lambda entry: entry['id']):
        set_id = item.get('property_set')
        if not set_id:
            continue
        target = by_id.get('%08X' % int(set_id))
        if target is None:
            continue
        member = '%08X' % item['id']
        if member not in target['members']:
            target['members'].append(member)


def build(source, stats_path, output, items_path=None):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    stats = json.loads(Path(stats_path).read_text(encoding='utf-8'))['stats']
    stat_key = {str(entry['id']): entry.get('legacy_key') or entry['key']
                for entry in stats}
    stats_by_name = {}
    for entry in stats:
        for name in (entry.get('legacy_key'), entry['key']):
            if name:
                stats_by_name[name] = entry
    sets = []
    for ident, row in raw['sets'].items():
        props = row.get('properties') or {}
        name = texts(props.get('Set_Name'))
        if not any(name.values()) or 'TBD' in (name.get('en') or ''):
            continue
        if props.get('Set_TraitSet_Class') == PVP_CLASS:
            continue
        bonuses = []
        for bonus in props.get('Set_ActiveCountDataList') or []:
            mods = []
            for mod in bonus.get('Mod_Array') or []:
                override = mod.get('Mod_DescriptionOverride')
                modified = mod.get('Mod_Modified')
                stat_name = stat_key.get(str(modified)) if modified else None
                if stat_name:
                    stat_name = FIX_STATS.get(stat_name, stat_name)
                if not stat_name:
                    # No stat provider: the description override survives as a
                    # special effect (`DatStatUtils.buildStatProvider`).
                    if isinstance(override, dict) and has_override_text(override):
                        mods.append({'kind': 'special_effect',
                                     'label_key': override_key(override),
                                     'label': texts(override)})
                    continue
                entry = {'kind': 'stat', 'stat': stat_name,
                         'operation': mod.get('Mod_Op')}
                progression = mod.get('Mod_Progression')
                if progression:
                    entry['progression'] = '%08X' % int(progression)
                else:
                    definition = stats_by_name.get(stat_name) or {}
                    if definition.get('type') in ('FLOAT', 'INTEGER'):
                        value = constant_value(mod, stat_name, stats_by_name)
                        operator = mod.get('Mod_Op') or 7
                        do_it = (mod.get('Mod_ModifierList') is not None
                                 or operator not in (6, 7)
                                 or abs(value or 0) > 0.001)
                        if not do_it:
                            # Zero ADD stat without modifiers: only the override stays.
                            if isinstance(override, dict) and has_override_text(override):
                                mods.append({'kind': 'special_effect',
                                             'label_key': override_key(override),
                                             'label': texts(override)})
                            continue
                        entry['constant'] = value
                    else:
                        entry['value'] = persistent_value(mod)
                if isinstance(override, dict):
                    entry['description_override_key'] = override_key(override)
                    entry['description_override'] = texts(override)
                mods.append(entry)
            effects = []
            for generator in bonus.get('Set_EffectDataList') or []:
                effect_id = generator.get('EffectGenerator_EffectID')
                if not effect_id:
                    continue
                effects.append({'id': int(effect_id),
                                'spellcraft': generator.get('EffectGenerator_EffectSpellcraft')})
            scripts = bonus.get('Set_StartScriptID')
            if isinstance(scripts, int):
                scripts = [scripts]
            bonuses.append({'count': bonus.get('Set_ActiveCount'),
                            'mods': mods,
                            'effects': effects,
                            'scripts': [('%08X' % int(value)) for value in scripts or []]})
        sets.append({
            'id': ident,
            'name': name,
            'level': props.get('Set_Level') if (props.get('Set_Level') or 0) >= 0 else None,
            'required_level': props.get('Set_LevelRequired'),
            'max_level': props.get('Set_MaxPlayerLevel') if (props.get('Set_MaxPlayerLevel') or 0) > 0 else None,
            'use_average_item_level': props.get('ItemGameSet_UseAverageItemLevelForSetLevel') == 1,
            'description': texts(props.get('Set_Description')),
            'icon': props.get('Set_Icon'),
            'members': ['%08X' % int(value) for value in props.get('Set_MemberList') or []],
            'bonuses': bonuses,
            'trait_set_class': props.get('Set_TraitSet_Class'),
        })
    sets.sort(key=lambda entry: entry['id'])
    add_tracery_members(sets, items_path)
    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'item-sets', 'count': len(sets), 'sets': sets}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/sets-raw.jsonl')
    parser.add_argument('--stats', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/stats.json')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/item-sets.json')
    parser.add_argument('--items', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/items-meta.json',
                        help='item catalogue, for tracery set members')
    args = parser.parse_args()
    result = build(args.source, args.stats, args.output, args.items)
    print('item sets: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
