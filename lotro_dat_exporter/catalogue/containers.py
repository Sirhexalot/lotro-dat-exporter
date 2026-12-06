"""Stage 2 for containers: items that open loot or hold a relic.

    python3 -m lotro_dat_exporter.catalogue.containers \
        --source ../lotro-data/containers-raw.json \
        --loot ../lotro-data/loot-tables.json \
        --output ../lotro-data/containers.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
RELIC_CLASS = 2219
USER_SELECTION_ACTION = 1879303890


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


def usage_treasure_list(properties, effects):
    """The discovery treasure list of a usage effect (scrolls)."""
    result = None
    for entry in properties.get('EffectGenerator_UsageEffectList') or []:
        effect_id = entry.get('EffectGenerator_EffectID')
        if not effect_id:
            continue
        effect = effects.get('%08X' % int(effect_id)) or {}
        template = (effect.get('properties') or {}).get(
            'Effect_Lootgen_DiscoveryTreasureListTemplate')
        if template:
            result = int(template)
    return result


def known(value, kinds, allowed):
    return value if kinds.get('%08X' % int(value)) in allowed else None


def build(source, loot_path, output, inventory_path=None, items_path=None):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    loot = json.loads(Path(loot_path).read_text(encoding='utf-8'))
    kinds = {ident: entry['kind'] for ident, entry in loot['tables'].items()}
    relics = set()
    if inventory_path and Path(inventory_path).is_file():
        for line in Path(inventory_path).read_text(encoding='utf-8').splitlines():
            parts = line.split()
            if len(parts) >= 2 and int(parts[1]) == RELIC_CLASS:
                relics.add(parts[0].upper())
    items = set()
    if items_path and Path(items_path).is_file():
        items = {ident for ident in json.loads(Path(items_path).read_text(
            encoding='utf-8'))['items'] for ident in ['%08X' % (ident['id'] & 0xffffffff)]}
    effects = raw.get('effects') or {}
    containers = {}
    for ident, row in raw['items'].items():
        if items and ident not in items:
            continue
        props = row.get('properties') or {}
        name = {lang: remove_marks(text) for lang, text in
                localized(props.get('Name')).items()}
        loot_attrs = {}

        def put(tag, value, allowed):
            table = known(value, kinds, allowed) if value else None
            if table:
                loot_attrs[tag] = int(table)

        put('filteredTrophyTableId', props.get('PackageItem_FilteredTrophyTableTemplate'),
            {'filteredTrophyTable'})
        put('weightedTreasureTableId', props.get('PackageItem_Freep_WeightedTreasureTableID'),
            {'weightedTreasureTable'})
        put('trophyListId', props.get('PackageItem_TrophyListTemplate'), {'trophyList'})
        put('filteredTrophyTableId', props.get('LootGen_FilteredTrophyTable'),
            {'filteredTrophyTable'})
        put('filteredTrophyTableId2', props.get('LootGen_FilteredTrophyTable2'),
            {'filteredTrophyTable'})
        put('filteredTrophyTableId3', props.get('LootGen_FilteredTrophyTable3'),
            {'filteredTrophyTable'})
        put('trophyListId', props.get('LootGen_TrophyList_Override'), {'trophyList'})
        put('barterTrophyListId', props.get('LootGen_BarterTrophyList'), {'trophyList'})
        put('treasureListId', props.get('LootGen_TreasureList_Override'),
            {'treasureList'})
        discovery = usage_treasure_list(props, effects)
        put('treasureListId', discovery, {'treasureList'})

        relic_id = props.get('ItemAdvancement_RunicToCreate')
        relic_id = int(relic_id) if relic_id and ('%08X' % int(relic_id)) in relics else None
        relic_list = props.get('ItemAdvancement_RunicLootListOverride')
        relic_list = known(relic_list, kinds, {'relicsList'}) if relic_list else None

        custom = props.get('LootGen_CustomSkirmishLootLookupTable')
        if loot_attrs or custom:
            entry = {'kind': 'items', 'name': name}
            entry.update(loot_attrs)
            if props.get('Usage_Action') == USER_SELECTION_ACTION:
                entry['openPolicy'] = 'USER_SELECTION'
            if props.get('PackageItem_BindAllItemsToAccount') == 1:
                entry['bindingPolicy'] = 'BIND_ON_ACCOUNT'
            if props.get('PackageItem_BindAllItemsToCharacter') == 1:
                entry['bindingPolicy'] = 'BIND_ON_CHARACTER'
            if props.get('PackageItem_UsePlayerAsContainerForMunging') == 1:
                entry['useCharacterForScaling'] = True
            if custom:
                entry['customSkirmishLootTableId'] = int(custom)
            containers[ident] = entry
        elif relic_id or relic_list:
            entry = {'kind': 'relics', 'name': name}
            if relic_id:
                entry['relicId'] = relic_id
            if relic_list:
                entry['relicsListId'] = int(relic_list)
            containers[ident] = entry

    result = {'schema': SCHEMA, 'kind': 'containers', 'count': len(containers),
              'containers': containers}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    temp.replace(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--source', type=Path, default=data / 'containers-raw.json')
    parser.add_argument('--loot', type=Path, default=data / 'loot-tables.json')
    parser.add_argument('--output', type=Path, default=data / 'containers.json')
    parser.add_argument('--inventory', type=Path,
                        default=data / 'full-dat-en-de-fr-2026-11-03/inventory.tsv')
    args = parser.parse_args()
    result = build(args.source, args.loot, args.output, args.inventory,
                   data / 'items-meta.json')
    print('containers: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
