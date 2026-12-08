"""Stage 2 for loot tables: the client's loot graph as XML-shaped entries.

The raw dump from `exporters/export_loot.py` keeps the property names. This module turns
it into the table map the site's loot graph reads: the same kinds and attribute
names as Companion's `loots.xml`, so consumers only change their loader.

    python3 -m llb.catalogue.loot \
        --source ../lotro-data/loot-raw.json --output ../lotro-data/loot-tables.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SCHEMA = 1
TABLES = Path(__file__).with_name('item_tables.json')
FREQUENCY = Path(__file__).with_name('loot_frequency.json')

KINDS = {1235: 'itemsTable', 2372: 'itemsTable',
         1236: 'treasureList',
         1237: 'trophyList', 1917: 'trophyList', 1918: 'trophyList',
         3307: 'weightedTreasureTable',
         3666: 'filteredTrophyTable',
         2229: 'relicsList',
         2239: 'relicsTreasureGroup'}
RELIC_CLASS = 2219
TROPHY_KINDS = {'trophyList'}
LEVEL_RANGE_PROPS = ('ze_skirmish_level', 'Advancement_Level')


def children(value):
    """Serialized array -> [(property name, value)]."""
    if not isinstance(value, list):
        return []
    return [(item.get('name'), item.get('value')) for item in value
            if isinstance(item, dict)]


def field(props, name, default=0):
    return (props or {}).get(name, default)


def build(source, items_path, tables_path, output, frequency_path=FREQUENCY,
          inventory_path=None):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))['records']
    items = {str(entry['id']) for entry in
             json.loads(Path(items_path).read_text(encoding='utf-8'))['items']}
    tables = json.loads(Path(tables_path).read_text(encoding='utf-8'))
    class_keys = tables['class_keys']
    race_keys = tables['race_keys']
    frequency = {str(entry['code']): entry['percent']
                 for entry in json.loads(Path(frequency_path).read_text(
                     encoding='utf-8'))['frequencies']}
    relics = set()
    if inventory_path and Path(inventory_path).is_file():
        for line in Path(inventory_path).read_text(encoding='utf-8').splitlines():
            parts = line.split()
            if len(parts) >= 2 and int(parts[1]) == RELIC_CLASS:
                relics.add(parts[0].upper())

    kinds = {}
    for ident, record in raw.items():
        kind = KINDS.get(record.get('class_index'))
        if kind:
            kinds[ident] = kind

    def item_known(value):
        return str(value) in items

    def chance(props, key):
        return frequency.get(str(field(props, key)))

    def integers(value):
        return [entry for _, entry in children(value) if isinstance(entry, int)]

    tables_out = {}
    for ident, record in raw.items():
        kind = KINDS.get(record.get('class_index'))
        if kind is None:
            continue
        props = record.get('properties') or {}
        entries = []
        if kind == 'itemsTable':
            for _, value in children(props.get('TreasureGroupProfile_ItemTable')):
                item = field(value, 'TreasureGroupProfile_ItemTable_Item')
                if not item_known(item):
                    continue
                entry = {'itemId': item,
                         'weight': field(value, 'TreasureGroupProfile_ItemTable_Weight')}
                quantity = field(value, 'TreasureGroupProfile_ItemTable_Quantity', 1)
                if quantity != 1:
                    entry['quantity'] = quantity
                entries.append(entry)
        elif kind == 'trophyList':
            for _, value in children(props.get('LootGen_TrophyList')):
                target = field(value, 'LootGen_TrophyList_ItemOrProfile')
                if not target:
                    continue
                entry = {'dropFrequency': chance(value, 'LootGen_TrophyList_DropFrequency')}
                if item_known(target):
                    entry['itemId'] = target
                elif kinds.get('%08X' % target) in ('itemsTable', 'treasureList'):
                    entry['treasureGroupProfileId'] = target
                else:
                    continue
                quantity = field(value, 'LootGen_TrophyList_ItemQuantity', 1)
                if quantity != 1:
                    entry['quantity'] = quantity
                if field(value, 'LootGen_TrophyList_GroupDrop'):
                    entry['groupDrop'] = 1
                entries.append(entry)
        elif kind == 'treasureList':
            for _, value in children(props.get('LootGen_TreasureList')):
                profile = field(value, 'LootGen_TreasureList_GroupProfile')
                if kinds.get('%08X' % profile) in ('itemsTable', 'treasureList'):
                    entries.append({'treasureGroupProfileId': profile,
                                    'weight': field(value, 'LootGen_TreasureList_Weight')})
        elif kind == 'weightedTreasureTable':
            for _, value in children(props.get('LootGen_WeightedTreasureTable')):
                trophy = field(value, 'LootGen_WeightedTreasureTable_TrophyList')
                if kinds.get('%08X' % trophy) in TROPHY_KINDS:
                    entries.append({'trophyListId': trophy,
                                    'weight': field(value,
                                                    'LootGen_WeightedTreasureTable_TrophyList_Weight')})
        elif kind == 'filteredTrophyTable':
            for _, value in children(props.get('LootGen_FilteredTreasureListArray')):
                target = field(value, 'LootGen_FilteredTrophyTable_EntryDID')
                entry = filter_entry(value, target, kinds, class_keys, race_keys)
                if entry is not None:
                    entries.append(entry)
        elif kind == 'relicsList':
            for _, value in children(props.get('RunicList_Array')):
                target = field(value, 'RunicList_RunicOrTreasureGroup')
                entry = {'dropFrequency': chance(value, 'RunicList_DropFrequency')}
                if ('%08X' % target) in relics:
                    entry['relicId'] = target
                elif kinds.get('%08X' % target) == 'relicsTreasureGroup':
                    entry['relicsTreasureGroupId'] = target
                else:
                    continue
                entries.append(entry)
        elif kind == 'relicsTreasureGroup':
            pulls = []
            for _, value in children(props.get('RunicTreasureGroup_PullCount_Array')):
                weight = field(value, 'RunicTreasureGroup_Weight')
                if not weight:
                    continue
                pulls.append({'count': field(value, 'RunicTreasureGroup_PullCount'),
                              'weight': weight})
            for _, value in children(props.get('RunicTreasureGroup_Array')):
                target = field(value, 'RunicTreasureGroup_Runic')
                if ('%08X' % target) in relics:
                    entries.append({'relicId': target,
                                    'weight': field(value, 'RunicTreasureGroup_Weight')})
            if pulls:
                entries = pulls + entries
        tables_out[ident] = {'kind': kind, 'entries': entries}

    result = {'schema': SCHEMA, 'kind': 'loot-tables', 'count': len(tables_out),
              'frequency': {str(code): value for code, value in frequency.items()},
              'tables': tables_out}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(output)
    return result


def filter_entry(value, target, kinds, class_keys, race_keys):
    target_kind = kinds.get('%08X' % target)
    if target_kind in TROPHY_KINDS:
        entry = {'trophyListId': target}
    elif target_kind == 'weightedTreasureTable':
        entry = {'weightedTreasureTableId': target}
    else:
        return None
    classes, races = [], []
    for name, element in children(value.get('EntityFilter_Array')):
        if name == 'EntityFilter_PropertySet':
            for prop, number in children(element):
                if prop == 'Agent_Class':
                    classes.append(number)
                elif prop == 'Agent_Species':
                    races.append(number)
                elif prop == 'ze_skirmish_difficulty':
                    entry['requiredDifficulty'] = number
                elif prop == 'WE_Player_Level_Cap':
                    entry['requiredLevelCap'] = number
        elif name == 'EntityFilter_PropertyRange':
            for key in ('EntityFilter_PropertyRange_Min', 'EntityFilter_PropertyRange_Max'):
                for prop, number in children((element or {}).get(key)):
                    if prop not in LEVEL_RANGE_PROPS:
                        continue
                    entry['minLevel' if key.endswith('Min') else 'maxLevel'] = number
    if classes:
        entry['requiredClass'] = ';'.join(class_keys.get(str(code), '') for code in classes)
    if races:
        entry['requiredRace'] = ';'.join(race_keys.get(str(code), '') for code in races)
    return entry


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--source', type=Path, default=data / 'loot-raw.json')
    parser.add_argument('--items', type=Path, default=data / 'items-meta.json')
    parser.add_argument('--output', type=Path, default=data / 'loot-tables.json')
    parser.add_argument('--inventory', type=Path,
                        default=data / 'full-dat-en-de-fr-2026-11-03/inventory.tsv')
    args = parser.parse_args()
    result = build(args.source, args.items, TABLES, args.output,
                   inventory_path=args.inventory)
    print('loot tables: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
