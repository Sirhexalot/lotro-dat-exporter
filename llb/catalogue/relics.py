"""Stage 2 for relics: the client's legendary relics as their own family.

The relics are client class 2219 (`Runic*`), not items. Their 706 records carry
`Runic_Name`, `Runic_Tier`, `Runic_Level`, `Runic_Type`,
`Relic_ValidContainerSlots`, `Mod_Array` and the usage gates, but no item
property at all: no quality, no category, no slot, no bind mode, no stack size.
None of the ids is in `items.json` and no item carries one of the names. A relic
is the thing a sealed item turns into: `ItemAdvancement_RunicToCreate` names it,
and the loot classes 2229 (`relicsList`) and 2239 (`relicsTreasureGroup`) list
it. So this is a family of its own; the item side of the relation is the
`relics` container kind that `containers.json` already writes.

What the client states on a relic, and what this stage keeps:

* `name` in DE/EN/FR (`Runic_Name`), markup cleaned like every other name
* `tier` (`Runic_Tier`; the client's relic tier, 1..10 for the first bands and
  51..100 for later ones) and `item_level` (`Runic_Level`, the level the stat
  curves are evaluated at — not a character level)
* `required_item_level` (`Runic_RequiredItemLevel`) and `min_level`
  (`Usage_MinLevel`, the character level the client gates on)
* `type` (`Runic_Type`, the relic type bitmask) and `types`
  (`RUNE`/`SETTING`/`GEM`/`CRAFTED_RELIC`), `container_slots`
  (`Relic_ValidContainerSlots`) and `slots` (`MAIN_HAND`/`RANGED_ITEM`/
  `CLASS_SLOT`/`BRIDLE`), `group` (`Relic_Group`); the bit labels follow LOTRO
  Companion's `MainDatRelicsLoader`
* `required_classes` (`Usage_RequiredClassList`, resolved through `classes.json`)
* `stats` (`Mod_Array`): every mod names a stat id that `stats.json` resolves
  to its key; a curve mod is evaluated at `item_level` and keeps the curve id,
  a constant mod keeps its value; a description override rides on its mod and
  is cleaned of markup
* `extra_stats` (`Runic_Mod_Array`, 18 records a second mod list)
* `effects` (`EffectGenerator_RunicEffectList`, resolved through `effects.json`)
* `sealed_items` — the items whose `ItemAdvancement_RunicToCreate` is this relic
  (`containers-raw.json`, with the item's cleaned name)
* `relic_lists` — the `relicsList` tables that can yield it
* `treasure_groups` — the `relicsTreasureGroup` tables that name it
* `refund` — `Runic_Deconstruction_TrophyListTemplate` and the heritage runes
  that deconstructing the relic yields (`loot-tables.json` + `items.json`)
* `deconstruction_value` (`Runic_Deconstruction_Value`), `icon`

A field the client does not carry is absent, never 0 or "unknown": no relic has
a set membership, a stack size, a barter price or a vendor, so those keys do not
exist. The raw `type` and `container_slots` stay beside their decoded `types` and
`slots`, because a consumer may want to check the bits itself.

    python3 -m llb.catalogue.relics \\
        --source ../lotro-data/relics-raw.json \\
        --containers ../lotro-data/containers-raw.json \\
        --loot-tables ../lotro-data/loot-tables.json \\
        --items ../lotro-data/items-2026-12-09/items.json \\
        --stats ../lotro-data/stats.json \\
        --progressions ../lotro-data/progressions.json \\
        --effects ~/.cache/llb-catalogue/effects.json \\
        --classes ~/.cache/llb-catalogue/classes.json \\
        --output ~/.cache/llb-catalogue/relics.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from .names import clean_name
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
# Fields of a mod that are not the stat's own value.
MOD_FIXED = {'Mod_Modified', 'Mod_Op', 'Mod_Progression', 'Mod_ProgressionFloor',
             'Mod_ProgressionCeiling', 'Mod_DescriptionOverride', 'Mod_ModifierList',
             'Mod_ModifierOp'}
REGEN_STATS = ('ICMR', 'ICPR', 'OCMR', 'OCPR')
RGB_TAG = re.compile(r'</?rgb[^>]*>')
# The client's Runic_Type and Relic_ValidContainerSlots bits, as LOTRO
# Companion's MainDatRelicsLoader decodes them (type: RUNE/SETTING/GEM/
# CRAFTED_RELIC = 1/2/4/8; slot: main hand/ranged item/class slot/bridle =
# 16/18/20/21). The raw value stays beside the labels.
TYPE_BITS = ((1 << 0, 'RUNE'), (1 << 1, 'SETTING'), (1 << 2, 'GEM'),
             (1 << 3, 'CRAFTED_RELIC'))
SLOT_BITS = ((1 << 16, 'MAIN_HAND'), (1 << 18, 'RANGED_ITEM'),
             (1 << 20, 'CLASS_SLOT'), (1 << 21, 'BRIDLE'))


def bit_labels(code, bits) -> list:
    """The set bits of a client bitmask, as the loader's own names."""
    if not isinstance(code, int):
        return []
    return [name for mask, name in bits if code & mask]


def localized(value, clean=True) -> dict:
    """A raw ``{language: text}`` block, cleaned; a missing language stays out."""
    if not isinstance(value, dict):
        return {}
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    result = {}
    for language in LANGUAGES:
        text = texts.get(language) or value.get('value')
        if isinstance(text, str) and text.strip():
            text = clean_name(text, language) if clean else text.strip()
            if text:
                result[language] = text
    return result


def locale_map(value) -> dict:
    """An already localized ``{language: text}`` map (items, effects, classes)."""
    if not isinstance(value, dict):
        return {}
    result = {}
    for language in LANGUAGES:
        text = value.get(language)
        if isinstance(text, str) and text.strip():
            text = clean_name(text, language)
            if text:
                result[language] = text
    return result


def clean_text(value) -> dict:
    """A mod description override: markup out, the client's line breaks kept."""
    if not isinstance(value, dict):
        return {}
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    result = {}
    for language in LANGUAGES:
        text = texts.get(language) or value.get('value')
        if not isinstance(text, str) or not text.strip():
            continue
        text = RGB_TAG.sub('', text).replace('\\n', '\n')
        lines = [clean_name(line, language) for line in text.split('\n')]
        text = '\n'.join(line for line in lines if line).strip()
        if text:
            result[language] = text
    return result


def progression_value(points, level):
    """The curve at a level, the same interpolation the item export uses."""
    if not points:
        return None
    if level <= points[0][0]:
        return points[0][1]
    if level >= points[-1][0]:
        return points[-1][1]
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        if x1 <= level <= x2:
            if x2 == x1:
                return y1
            return y1 + (y2 - y1) * (level - x1) / (x2 - x1)
    return points[-1][1]


def number(value, definition):
    """The value as the catalogue writes it: integer stats as int, else 2 digits."""
    if definition.get('percentage'):
        value = value * 100
    if (definition.get('legacy_key') or definition.get('key')) in REGEN_STATS:
        value = value * 60
    if definition.get('type') == 'INTEGER':
        return int(value + 0.5) if value >= 0 else -int(-value + 0.5)
    value = round(value, 2)
    return int(value) if float(value).is_integer() else value


def mods(items, stats, progressions, level, fixed):
    """Mods of one list, every stat id resolved through `stats.json`."""
    result = []
    unresolved = 0
    for mod in items or []:
        if not isinstance(mod, dict):
            continue
        modified = mod.get('Mod_Modified')
        definition = stats.get(modified)
        if definition is None:
            unresolved += 1
            continue
        key = definition.get('legacy_key') or definition.get('key')
        entry = {'stat': key}
        if mod.get('Mod_Op') is not None:
            entry['operation'] = mod['Mod_Op']
        curve = mod.get('Mod_Progression')
        if curve:
            points = progressions.get('%08X' % int(curve))
            value = progression_value(points, level) if points else None
            if value is None:
                unresolved += 1
                continue
            floor = mod.get('Mod_ProgressionFloor')
            ceiling = mod.get('Mod_ProgressionCeiling')
            if isinstance(floor, (int, float)):
                value = max(value, floor)
            if isinstance(ceiling, (int, float)):
                value = min(value, ceiling)
            entry['progression'] = '%08X' % int(curve)
            entry['value'] = number(value, definition)
        else:
            values = [value for name, value in mod.items() if name not in fixed]
            numeric = [value for value in values if isinstance(value, (int, float))]
            if not numeric:
                unresolved += 1
                continue
            entry['value'] = number(float(numeric[0]), definition)
        override = mod.get('Mod_DescriptionOverride')
        if isinstance(override, dict):
            text = clean_text(override)
            if text:
                entry['description_override'] = text
                if isinstance(override.get('key'), str):
                    entry['description_override_key'] = override['key']
        result.append(entry)
    return result, unresolved


def item_name(value) -> dict:
    """A name from the built items.json (`name`) or the raw export (`n`)."""
    return locale_map(value)


def sealed_item(row) -> dict:
    entry = {'id': row['id'], 'name': localized((row.get('properties') or {}).get('Name'))}
    return entry


def build(source, output=None, containers_path=None, loot_path=None,
          items_path=None, stats_path=None, progressions_path=None,
          effects_path=None, classes_path=None) -> dict:
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    records = raw['records']
    stats = {entry['id']: entry for entry in json.loads(
        Path(stats_path).read_text(encoding='utf-8'))['stats']} if stats_path else {}
    progressions = json.loads(Path(progressions_path).read_text(
        encoding='utf-8'))['progressions'] if progressions_path else {}
    loot = json.loads(Path(loot_path).read_text(encoding='utf-8'))['tables'] \
        if loot_path else {}
    items = {}
    if items_path and Path(items_path).is_file():
        source_items = json.loads(Path(items_path).read_text(encoding='utf-8'))['items']
        items = {ident: (row.get('name') or row.get('n') or {})
                 for ident, row in source_items.items()}
    effects = {}
    if effects_path and Path(effects_path).is_file():
        for entry in json.loads(Path(effects_path).read_text(encoding='utf-8'))['effects']:
            effects[str(entry['id'])] = entry
    classes = {}
    if classes_path and Path(classes_path).is_file():
        for entry in json.loads(Path(classes_path).read_text(encoding='utf-8'))['classes']:
            classes[entry.get('code')] = entry

    sealed = {}
    relic_lists = {}
    list_items = {}
    if containers_path and Path(containers_path).is_file():
        containers = json.loads(Path(containers_path).read_text(encoding='utf-8'))
        for ident, row in (containers.get('items') or {}).items():
            properties = row.get('properties') or {}
            target = properties.get('ItemAdvancement_RunicToCreate')
            if isinstance(target, int):
                sealed.setdefault('%08X' % target, []).append(
                    sealed_item({'id': ident, 'properties': properties}))
            listed = properties.get('ItemAdvancement_RunicLootListOverride')
            if isinstance(listed, int):
                list_items.setdefault('%08X' % listed, []).append(
                    sealed_item({'id': ident, 'properties': properties}))

    direct_lists = {}
    direct_groups = {}
    for table_id, table in loot.items():
        for row in table.get('entries') or []:
            target = row.get('relicId')
            if not isinstance(target, int):
                continue
            ident = '%08X' % target
            if ident not in records:
                continue
            if table.get('kind') == 'relicsList':
                direct_lists.setdefault(ident, []).append(
                    {'table': table_id, 'drop_frequency': row.get('dropFrequency')})
            elif table.get('kind') == 'relicsTreasureGroup':
                direct_groups.setdefault(ident, []).append(
                    {'table': table_id, 'weight': row.get('weight')})

    rows = {}
    unresolved_stats = 0
    for ident, row in sorted(records.items()):
        properties = row.get('properties') or {}
        level = int(properties.get('Runic_Level') or 0)
        entry = {'id': ident, 'name': localized(properties.get('Runic_Name'))}
        required_item_level = properties.get('Runic_RequiredItemLevel')
        if isinstance(required_item_level, int):
            entry['required_item_level'] = required_item_level
        if isinstance(properties.get('Usage_MinLevel'), int):
            entry['min_level'] = properties['Usage_MinLevel']
        if isinstance(properties.get('Runic_Type'), int):
            entry['type'] = properties['Runic_Type']
            types = bit_labels(properties['Runic_Type'], TYPE_BITS)
            if types:
                entry['types'] = types
        if isinstance(properties.get('Relic_Group'), int):
            entry['group'] = properties['Relic_Group']
        if isinstance(properties.get('Relic_ValidContainerSlots'), int):
            entry['container_slots'] = properties['Relic_ValidContainerSlots']
            slots = bit_labels(properties['Relic_ValidContainerSlots'], SLOT_BITS)
            if slots:
                entry['slots'] = slots
        if isinstance(properties.get('Runic_Tier'), int):
            entry['tier'] = properties['Runic_Tier']
        if isinstance(properties.get('Runic_Level'), int):
            entry['item_level'] = properties['Runic_Level']
        if isinstance(properties.get('Runic_Deconstruction_Value'), int):
            entry['deconstruction_value'] = properties['Runic_Deconstruction_Value']
        icon = properties.get('Runic_ExaminationIcon') or properties.get('Icon_Layer_ImageDID')
        if isinstance(icon, int):
            entry['icon'] = icon
        required = [code for code in properties.get('Usage_RequiredClassList') or []
                    if isinstance(code, int)]
        if required:
            entry['required_classes'] = []
            for code in required:
                known = classes.get(code) or {}
                row_class = {'code': code}
                if known.get('key'):
                    row_class['key'] = known['key']
                if known.get('name'):
                    row_class['name'] = locale_map(known['name'])
                entry['required_classes'].append(row_class)
        stats_list, unresolved = mods(properties.get('Mod_Array'), stats, progressions,
                                      level, MOD_FIXED)
        unresolved_stats += unresolved
        if stats_list:
            entry['stats'] = stats_list
        extra_raw = []
        for mod in properties.get('Runic_Mod_Array') or []:
            if not isinstance(mod, dict):
                continue
            extra_raw.append({(name[len('Runic_'):]
                               if name.startswith('Runic_') else name): value
                              for name, value in mod.items()})
        extra, unresolved = mods(extra_raw, stats, progressions, level, MOD_FIXED)
        unresolved_stats += unresolved
        if extra:
            entry['extra_stats'] = extra
        found_effects = []
        for generator in properties.get('EffectGenerator_RunicEffectList') or []:
            effect_id = (generator or {}).get('EffectGenerator_EffectID')
            if not isinstance(effect_id, int):
                continue
            known = effects.get(str(effect_id)) or {}
            effect = {'id': effect_id}
            name = locale_map(known.get('name'))
            if name and not re.search(r'\b(DNT|TBD)\b', name.get('en') or ''):
                effect['name'] = name
            if isinstance(known.get('icon'), int):
                effect['icon'] = known['icon']
            found_effects.append(effect)
        if found_effects:
            entry['effects'] = found_effects
        if sealed.get(ident):
            entry['sealed_items'] = sorted(sealed[ident], key=lambda row: row['id'])
        if direct_lists.get(ident):
            entry['relic_lists'] = sorted(direct_lists[ident],
                                          key=lambda row: row['table'])
        if direct_groups.get(ident):
            entry['treasure_groups'] = sorted(direct_groups[ident],
                                              key=lambda row: row['table'])
        refund_table = properties.get('Runic_Deconstruction_TrophyListTemplate')
        if isinstance(refund_table, int) and ('%08X' % refund_table) in loot:
            table = loot['%08X' % refund_table]
            refund = {'trophy_list': '%08X' % refund_table, 'items': []}
            for line in table.get('entries') or []:
                item_id = line.get('itemId')
                if not isinstance(item_id, int):
                    continue
                refund_row = {'item': '%08X' % item_id}
                name = item_name(items.get('%08X' % item_id))
                if name:
                    refund_row['name'] = name
                if line.get('dropFrequency') is not None:
                    refund_row['chance'] = line['dropFrequency']
                refund['items'].append(refund_row)
            entry['refund'] = refund
        rows[ident] = entry

    def count(predicate) -> int:
        return sum(1 for row in rows.values() if predicate(row))

    def without(language) -> int:
        return count(lambda row: language not in (row['name'] or {}))

    by_type = {}
    by_types = {}
    by_tier = {}
    by_level = {}
    for row in rows.values():
        by_type[str(row['type'])] = by_type.get(str(row['type']), 0) + 1
        for name in row.get('types') or []:
            by_types[name] = by_types.get(name, 0) + 1
        by_tier[str(row['tier'])] = by_tier.get(str(row['tier']), 0) + 1
        by_level[str(row['item_level'])] = by_level.get(str(row['item_level']), 0) + 1

    result = {
        'schema': SCHEMA,
        'generator_version': __version__,
        'kind': 'relics',
        'count': len(rows),
        'sources': sources(source, containers_path, loot_path, items_path,
                           stats_path, progressions_path, effects_path, classes_path),
        'counts': {
            'relics': len(rows),
            'with_name_de': len(rows) - without('de'),
            'with_name_en': len(rows) - without('en'),
            'with_name_fr': len(rows) - without('fr'),
            'without_name_de': without('de'),
            'without_name_en': without('en'),
            'without_name_fr': without('fr'),
            'with_stats': count(lambda row: bool(row.get('stats'))),
            'stats': sum(len(row.get('stats') or []) for row in rows.values()),
            'unresolved_stats': unresolved_stats,
            'with_extra_stats': count(lambda row: bool(row.get('extra_stats'))),
            'extra_stats': sum(len(row.get('extra_stats') or []) for row in rows.values()),
            'with_special_effect': count(lambda row: any(
                mod.get('description_override') for mod in row.get('stats') or [])),
            'with_effects': count(lambda row: bool(row.get('effects'))),
            'with_sealed_item': count(lambda row: bool(row.get('sealed_items'))),
            'sealed_items': sum(len(row.get('sealed_items') or []) for row in rows.values()),
            'with_relic_list': count(lambda row: bool(row.get('relic_lists'))),
            'relic_lists': sum(len(row.get('relic_lists') or []) for row in rows.values()),
            'with_treasure_group': count(lambda row: bool(row.get('treasure_groups'))),
            'treasure_groups': sum(len(row.get('treasure_groups') or [])
                                   for row in rows.values()),
            'with_refund': count(lambda row: bool(row.get('refund'))),
            'refund_rows': sum(len((row.get('refund') or {}).get('items') or [])
                               for row in rows.values()),
            'with_source': count(lambda row: bool(row.get('sealed_items')
                                                 or row.get('relic_lists')
                                                 or row.get('treasure_groups'))),
            'without_source': count(lambda row: not (row.get('sealed_items')
                                                     or row.get('relic_lists')
                                                     or row.get('treasure_groups'))),
            'with_required_item_level': count(lambda row: 'required_item_level' in row),
            'with_min_level': count(lambda row: 'min_level' in row),
            'with_class_restriction': count(lambda row: 'required_classes' in row),
            'by_type': dict(sorted(by_type.items(), key=lambda item: int(item[0]))),
            'by_types': dict(sorted(by_types.items())),
            'by_tier': dict(sorted(by_tier.items(), key=lambda item: int(item[0]))),
            'by_level': dict(sorted(by_level.items(), key=lambda item: int(item[0]))),
        },
        'relics': rows,
    }
    if output:
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        temp = output.with_name(output.name + '.new')
        temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n',
                        encoding='utf-8', newline='\n')
        temp.replace(output)
    return result


def sources(*paths) -> dict:
    """sha256 per input file, so the file names the state it was built from."""
    out = {}
    for path in paths:
        if path is None:
            continue
        path = Path(path)
        if path.is_file():
            out[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    cache = Path.home() / '.cache/llb-catalogue'
    parser.add_argument('--source', type=Path, default=data / 'relics-raw.json')
    parser.add_argument('--containers', type=Path, default=data / 'containers-raw.json',
                        help='raw container export, for ItemAdvancement_RunicToCreate')
    parser.add_argument('--loot-tables', type=Path, default=data / 'loot-tables.json')
    parser.add_argument('--items', type=Path, default=cache / 'items.json',
                        help='built items.json of this build, for refund names')
    parser.add_argument('--stats', type=Path, default=data / 'stats.json')
    parser.add_argument('--progressions', type=Path, default=data / 'progressions.json')
    parser.add_argument('--effects', type=Path, default=cache / 'effects.json')
    parser.add_argument('--classes', type=Path, default=cache / 'classes.json')
    parser.add_argument('--output', type=Path, default=cache / 'relics.json')
    args = parser.parse_args()
    result = build(args.source, args.output, args.containers, args.loot_tables,
                   args.items, args.stats, args.progressions, args.effects,
                   args.classes)
    counts = result['counts']
    print('relics: %(relics)d (%(stats)d stats, %(with_sealed_item)d sealed, '
          '%(with_source)d with a source, %(without_source)d without) -> %(path)s'
          % {**counts, 'path': args.output})
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
