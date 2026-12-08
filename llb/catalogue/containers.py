"""Stage 2 for containers: items that open loot or hold a relic.

    python3 -m llb.catalogue.containers \
        --source ../lotro-data/containers-raw.json \
        --loot ../lotro-data/loot-tables.json \
        --output ../lotro-data/containers.json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from .edges import vocabulary
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
RELIC_CLASS = 2219
USER_SELECTION_ACTION = 1879303890
DATA = Path.home() / 'Developer/Lotro/lotro-data'
ITEMS = Path.home() / '.cache/llb-catalogue/items.json'
CATALOGUE_CLASSES = DATA / 'classes.json'

# The six container attributes that the website resolves into loot rows.
LOOT_TABLES = (
    ('filteredTrophyTableId', 'filteredTrophyTable'),
    ('filteredTrophyTableId2', 'filteredTrophyTable'),
    ('filteredTrophyTableId3', 'filteredTrophyTable'),
    ('trophyListId', 'trophyList'),
    ('treasureListId', 'treasureList'),
    ('weightedTreasureTableId', 'weightedTreasureTable'),
)


def tier(name):
    match = re.search(r'Tier\s*(\d+)\s*(\+)?', name or '', re.I)
    return (match.group(1), bool(match.group(2))) if match else ('', False)


def resolve(graph, kind, ident, class_key=None, difficulty=None, factor=1.0,
            depth=0, path=frozenset()):
    """Resolve one loot table using the website's lootgraph rules."""
    ident = str(int(ident)) if ident else ''
    key = (kind, ident)
    table = graph.get(key)
    if table is None or depth > 9 or key in path:
        return []
    path = path | {key}
    entries = table['entries']
    total = sum(float(e.get('weight') if e.get('weight') is not None
                      else e.get('dropFrequency') or 0)
                for e in entries) or 1.0
    result = []
    for entry in entries:
        if kind == 'filteredTrophyTable':
            classes = [value for value in str(entry.get('requiredClass') or '').split(';')
                       if value]
            if classes and class_key not in classes:
                continue
            required = str(entry.get('requiredDifficulty') or '').strip()
            if required:
                if not difficulty:
                    continue
                try:
                    if int(required) > int(difficulty):
                        continue
                except ValueError:
                    continue
            share = 1.0
        elif entry.get('dropFrequency') is not None:
            share = float(entry.get('dropFrequency') or 0)
        else:
            share = float(entry.get('weight') or 0) / total
        chance = round(factor * share, 6)
        if chance <= 0:
            continue
        if entry.get('itemId'):
            try:
                item_id = '%08X' % (int(entry['itemId']) & 0xffffffff)
            except (TypeError, ValueError):
                continue
            result.append((item_id, chance))
            continue
        child = next(((field, child_kind) for field, child_kind in (
            ('treasureGroupProfileId', 'itemsTable'), ('trophyListId', 'trophyList'),
            ('weightedTreasureTableId', 'weightedTreasureTable'),
            ('treasureListId', 'treasureList')) if entry.get(field)), None)
        if child:
            field, child_kind = child
            result.extend(resolve(graph, child_kind, entry[field], class_key,
                                  difficulty, chance, depth + 1, path))
    return result


def build_dropped_in(containers_path, loot_path, items_path, classes_path, output):
    """Build the consumer-facing loot containers and unique dropped_in edges."""
    raw = json.loads(Path(containers_path).read_text(encoding='utf-8'))['containers']
    loot = json.loads(Path(loot_path).read_text(encoding='utf-8'))['tables']
    items = json.loads(Path(items_path).read_text(encoding='utf-8'))['items']
    class_rows = json.loads(Path(classes_path).read_text(encoding='utf-8'))['classes']
    class_names = {row['key']: row.get('name', {}).get('en') or row['key']
                   for row in class_rows if row.get('key')}
    graph = {(table['kind'], str(int(ident, 16))): table
             for ident, table in loot.items()}
    records, edges = {}, {}
    for ident, container in raw.items():
        if container.get('kind') != 'items':
            continue
        name = (items.get(ident) or {}).get('name') or {}
        english = name.get('en') or (container.get('name') or {}).get('en') or ''
        difficulty, plus = tier(english)
        by_item, has_class_filter = {}, False
        for field, kind in LOOT_TABLES:
            table_id = container.get(field)
            if not table_id:
                continue
            table = graph.get((kind, str(int(table_id))))
            if table is None:
                continue
            filtered = kind == 'filteredTrophyTable'
            table_has_class_filter = filtered and any(
                str(entry.get('requiredClass') or '').strip()
                for entry in table['entries'])
            has_class_filter |= table_has_class_filter
            candidates = ([''] + sorted(class_names)) if table_has_class_filter else ['']
            for class_key in candidates:
                for item, probability in resolve(graph, kind, table_id, class_key,
                                                 difficulty or None):
                    bucket = by_item.setdefault(item, {})
                    bucket[class_key] = min(
                        1.0, bucket.get(class_key, 0.0) + probability)
        rows = []
        for item, chances in sorted(by_item.items()):
            if has_class_filter:
                neutral = chances.get('', 0.0)
                grouped = {}
                for key in class_names:
                    value = round(min(1.0, neutral + chances.get(key, 0.0)), 5)
                    if value:
                        grouped.setdefault(value, []).append(key)
                if neutral:
                    rows.append({'item': item, 'chance': round(neutral, 5),
                                 'classes': []})
                for value, keys in sorted(grouped.items()):
                    # The neutral chance is already represented by the empty
                    # class row and must not also duplicate those items.
                    if value == round(neutral, 5):
                        continue
                    rows.append({'item': item, 'chance': value,
                                 'classes': sorted(keys,
                                                   key=lambda x: class_names[x])})
            else:
                rows.append({'item': item, 'chance': round(chances.get('', 0.0), 5),
                             'classes': []})
            if rows and rows[-1]['item'] == item:
                edges[(ident, item)] = {
                    'from': {'type': 'item', 'id': item},
                    'to': {'type': 'container', 'id': ident}, 'kind': 'dropped_in',
                    'attributes': {}, 'source': 'ct'}
        records[ident] = {'id': ident, 'name': {lang: name.get(lang) or english
                                                for lang in LANGUAGES},
                          'tier': difficulty, 'tier_plus': plus, 'rows': rows}
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    payload = {'schema': 1, 'generator_version': __version__, 'kind': 'containers', 'count': len(records),
               'containers': records}
    (output / 'containers.json').write_text(
        json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + '\n',
        encoding='utf-8', newline='\n')
    (output / 'container-edges.json').write_text(
        json.dumps({'schema': 1, 'generator_version': __version__, 'kind': 'container-edges',
                    'vocabulary': vocabulary(), 'edges': list(edges.values())},
                   ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    return payload, list(edges.values())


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

    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'containers', 'count': len(containers),
              'containers': containers}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path, default=DATA / 'containers.json')
    parser.add_argument('--loot', type=Path, default=DATA / 'loot-tables.json')
    parser.add_argument('--items', type=Path, default=ITEMS)
    parser.add_argument('--classes', type=Path, default=CATALOGUE_CLASSES)
    parser.add_argument('--output', type=Path, default=Path.home() / '.cache/llb-catalogue')
    args = parser.parse_args()
    result, edges = build_dropped_in(args.source, args.loot, args.items,
                                     args.classes, args.output)
    print('containers: %d, dropped_in edges: %d -> %s' %
          (result['count'], len(edges), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
