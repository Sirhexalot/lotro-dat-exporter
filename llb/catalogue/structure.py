"""Explicit place, type and permission fields for deeds and quests.

The catalogue's linear ``path`` is a navigation tree and mixes geographic
places with type/system tabs and thematic buckets.  This module keeps the
existing path untouched and adds language-neutral fields, one set per family:

* deeds: ``regions``, ``zones``, ``areas``, ``place_sources``, ``type``,
  ``class`` (only class deeds), ``deed_filter``, ``deed_tab``, ``deed_group``,
  ``min_level``;
* quests: ``regions``, ``zones``, ``areas``, ``place_sources``, ``category_id``,
  ``topic``, ``class`` (a sorted list), ``origin``, ``event``,
  ``world_event_ids``.

Place keys use the catalogue's own area-tree keys (``region:``, ``zone:``,
``area:``); display text stays in ``area_tree``.  Every value comes from a
client field or an explicit table; a gap stays empty (an empty list or an
absent optional scalar), never an invented place.

Sources and the exact evidence rules are documented in
``docs/catalogue-structure.md`` and ``docs/sources.md``.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

TABLES_PATH = Path(__file__).with_name('structure_tables.json')
TABLES = json.loads(TABLES_PATH.read_text(encoding='utf-8'))
DEED_TYPES = TABLES['deed_types']
DEED_FILTERS = TABLES['deed_filters']
QUEST_CATEGORY_EVENTS = TABLES['quest_category_events']
QUEST_CATEGORY_ALIASES = TABLES['quest_category_aliases']
MOB_DIVISIONS = TABLES['mob_divisions']
WORLD_EVENT_EVENTS = TABLES['world_event_events']
TOPIC_WORLD_EVENTS = set(TABLES['topic_world_events'])

PLACEHOLDERS = {
    'unexplored territory', 'unerforschtes gebiet', 'territoire inexploré',
    'unknown', 'unbekannt', 'inconnu', 'unassigned', 'seamia',
}

# QuestCategory English labels that name a class, the class Categories used by
# the builder (Beorning is an origin category in the client, not a class quest
# category) and the origin labels including the client's "Human" (code 17).
CLASS_CATEGORIES = {
    'Burglar', 'Captain', 'Champion', 'Guardian', 'Hunter', 'Lore-master',
    'Minstrel', 'Rune-keeper', 'Warden', 'Brawler', 'Mariner',
}
ORIGIN_CATEGORIES = {
    'Hobbit': 'Hobbit', 'Human': 'Human', 'Man': 'Human', 'Elf': 'Elf',
    'Dwarf': 'Dwarf', 'High Elf': 'High Elf', 'Beorning': 'Beorning',
    'Stout-axe': 'Stout-axe', 'River Hobbit': 'River Hobbit',
}
FESTIVAL_CATEGORIES = {
    'Festival', 'Spring Festival', 'Harvest Festival', 'Anniversary Event',
    'Midsummer', 'Midsummer: The Banquet', 'Midsummer: Gathering Guests',
    'Farmers Faire', 'Hobnanigans', 'Frostbluff',
    'Mission: Anniversary Event',
}
EPIC_CATEGORIES = {
    'The Black Book of Mordor',
    'The Legacy of Durin and the Trials of the Dwarves',
    'The Song of Waves and Wind', '...and the Verses of Victory',
    'Before the Shadow, Book 1', 'Before the Shadow, Book 2',
    'Before the Shadow, Book 3', 'Before the Shadow, Prologue',
    'Before the Shadow, Afterword',
}
INSTANCE_WORDS = (
    'Instances', 'Instance', 'Abyss of Mordath', 'Naerband', 'Seregost',
    'Thikil-gundu', 'Thaurisgar', 'Sant Lhoer', 'Sagroth', 'Gwathrenost',
    'Sarch Vorn', 'Great Barrows', 'Helegrod', 'Fornost', 'Annúminas',
)
TOPIC_WORLD_EVENT_WORDS = (
    'festivalactive', 'anniversary_event_active', 'birthday_active',
    'farmersfair', 'midsummerfestival',
)

# Fallback class-code table matching lotro-data/classes.json; the file is read
# when present so a class added to the client is not guessed here.
DEFAULT_CLASS_CODES = {
    172: 'Champion', 24: 'Captain', 31: 'Minstrel', 185: 'Lore-master',
    23: 'Guardian', 40: 'Burglar', 162: 'Hunter', 193: 'Rune-keeper',
    194: 'Warden', 214: 'Beorning', 215: 'Brawler', 216: 'Mariner',
}


def _area_name(record):
    props = record.get('properties') or {}
    for key in ('Area_Name', 'Dungeon_Name'):
        texts = (props.get(key) or {}).get('texts') or {}
        if (texts.get('en') or '').strip():
            return texts['en'].strip()
    return (((record.get('title') or {}).get('texts') or {}).get('en') or '').strip() or None


def _placeholder_name(name):
    return not name or name.strip().lower() in PLACEHOLDERS or \
        'unexplored territory' in name.lower()


def _walk_dicts(container, out):
    stack = [container]
    while stack:
        current = stack.pop()
        if isinstance(current, list):
            stack.extend(current)
        elif isinstance(current, dict):
            out.append(current)
            for value in current.values():
                if isinstance(value, (list, dict)):
                    stack.append(value)


def _events_of(record):
    out = []
    for objective in record.get('objectives') or []:
        _walk_dicts(objective.get('Quest_CompletionConditionArray'), out)
    return [event for event in out
            if isinstance(event, dict) and 'QuestEvent_ID' in event]


def _hex_ident(value):
    if value is None:
        return None
    try:
        return '%08X' % (int(value) & 0xffffffff)
    except (TypeError, ValueError):
        return None


def load_deed_groups(path):
    """Deed UI tab -> group from client record 70008CDB in raw.jsonl."""
    if not path or not Path(path).is_file():
        return {}
    with Path(path).open(encoding='utf-8') as stream:
        for line in stream:
            if '70008CDB' not in line:
                continue
            try:
                record = json.loads(line)
            except (ValueError, TypeError):
                continue
            if record.get('id') != '70008CDB':
                continue
            props = record.get('properties') or {}
            groups = {}
            for row in props.get('Accomplishment_DeedUIGroups_Array') or []:
                if not isinstance(row, dict):
                    continue
                group = row.get('Accomplishment_DeedUIGroup')
                if group is None:
                    continue
                for tab in row.get('Accomplishment_UITab_Array') or []:
                    try:
                        groups[int(tab)] = int(group)
                    except (TypeError, ValueError):
                        pass
            return groups
    return {}


def load_class_codes(path):
    """Usage_RequiredClassList code -> canonical English class key."""
    if path and Path(path).is_file():
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        mapping = {}
        for row in data.get('classes') or []:
            code = row.get('code')
            name = (row.get('name') or {}).get('en')
            if isinstance(code, int) and name:
                mapping[code] = 'Mariner' if name == 'Corsair' else name
        if mapping:
            return mapping
    return dict(DEFAULT_CLASS_CODES)


def load_instance_quests(path):
    """quest id -> set of (cluster_id, English cluster label) from the finder."""
    if not path or not Path(path).is_file():
        return {}
    raw = json.loads(Path(path).read_text(encoding='utf-8'))
    result = defaultdict(set)
    for entry in raw.get('instances') or []:
        cluster = (entry.get('cluster') or {}).get('en')
        if not cluster:
            continue
        category = entry.get('category')
        sites = [entry.get('quest')] if entry.get('quest') else []
        sites += list(entry.get('quests') or [])
        for quest in sites:
            if quest:
                result[quest].add((str(category) if category is not None else cluster,
                                   cluster))
    return result


def build_structure(*, export_dir, source, enums, region_of, place, map_place,
                    landblocks, did_blocks, did_places, giver_of,
                    quest_path_places, quest_path_labels, deed_path_places,
                    classes_path=None, instance_finder_path=None):
    """Return (deed_fields, quest_fields, extra_area_labels).

    ``quest_path_places`` / ``deed_path_places`` map id -> (zone, area) of the
    existing path, or None when the path has no geographic part.  Both are used
    only for the existing path's own entries (fallback/provenance) and for
    quest references from deeds; the new fields never move ``path``.
    """
    enums_q = enums.get('QuestCategory') or {}
    area_by_id = {record['id'].upper(): record for record in source.areas}
    area_names = {}
    area_texts = {}
    for record in source.areas:
        name = _area_name(record)
        if not name:
            continue
        area_names[record['id'].upper()] = name
        props = record.get('properties') or {}
        value = (props.get('Area_Name') or props.get('Dungeon_Name') or {})
        texts = value.get('texts') or {}
        if name not in area_texts:
            area_texts[name] = {
                locale: (texts.get(locale) or name).strip()
                for locale in ('en', 'de', 'fr')
            }

    aliases = {zone: zone for zone in region_of}

    def territory_name(area_id):
        record = area_by_id.get(_hex_ident(area_id))
        if record is None:
            return None
        props = record.get('properties') or {}
        parent = props.get('Area_Territory')
        if parent is not None:
            record = area_by_id.get(_hex_ident(parent))
            if record is None:
                return None
            props = record.get('properties') or {}
        return ((props.get('Area_Name') or {}).get('texts', {}).get('en') or '').strip() or None

    def zone_from_area_id(area_id):
        hid = _hex_ident(area_id)
        if hid is None or hid not in area_names:
            return None
        raw_name = area_names.get(hid) or ''
        if _placeholder_name(raw_name):
            return None
        name = territory_name(area_id)
        if name:
            if _placeholder_name(name):
                return None
            if name in aliases:
                return aliases[name]
            if name in region_of:
                return name
            if "King's Gondor" in name:
                return "King's Gondor"
            zone, _, _ = place(name)
            if zone:
                return zone
            for zone_name in region_of:
                if name.startswith(zone_name) or zone_name.startswith(name):
                    return zone_name
        own = area_names.get(hid)
        if own:
            if _placeholder_name(own):
                return None
            if "King's Gondor" in own:
                return "King's Gondor"
            if own in region_of:
                return own
            zone, _, _ = place(own)
            if zone:
                return zone
        return None

    def subarea_from_area_id(area_id, zone):
        """The client's own area record names a sub-area when it is an area."""
        hid = _hex_ident(area_id)
        record = area_by_id.get(hid)
        if record is None or zone is None:
            return None
        props = record.get('properties') or {}
        if props.get('Area_Territory') is None:
            return None
        own = area_names.get(hid)
        if _placeholder_name(own) or own == zone:
            return None
        return own

    def area_key(zone, area_name):
        if not zone or not area_name or area_name == zone:
            return None
        return 'area:%s:%s' % (zone, area_name)

    extra_area_labels = {}

    def register_area(zone, area_name):
        raw_name = area_name
        area_name = area_name.strip()
        key = area_key(zone, area_name)
        if key is None:
            return None
        if key not in extra_area_labels:
            labels = (area_texts.get(raw_name) or area_texts.get(area_name) or {
                locale: area_name for locale in ('en', 'de', 'fr')})
            extra_area_labels[key] = dict(labels)
        return key

    def zone_key(name):
        return 'zone:' + name

    def region_key(zone):
        region = region_of.get(zone)
        return 'region:' + region if region else None

    # ------------------------------------------------------------ quest categories
    def zone_of_label(label):
        """QuestCategory / AccomplishmentCompleteCategory label -> (zone, area)."""
        if not label:
            return None, None
        zone, area, merged = place(label)
        if zone and zone in region_of:
            return zone, None if merged else area
        placed = map_place(label)
        if placed:
            zone, area = placed
            if zone and zone in region_of:
                return zone, area
        if ': ' in label:
            _, suffix = label.split(': ', 1)
            candidates = [zone_name for zone_name in region_of
                          if zone_name.split(',')[0].strip().lower()
                          == suffix.strip().lower()]
            if len(candidates) == 1:
                return candidates[0], None
        return None, None

    def category_place(label):
        """Quest category alias resolution, with article tolerance and suffix."""
        if not label:
            return None, None, None
        variants = [label]
        if label.startswith('The '):
            variants.append(label[4:])
        else:
            variants.append('The ' + label)
        for variant in variants:
            zone, area, merged = place(variant)
            if zone and zone in region_of:
                return zone, (None if merged or area == zone else area), 'place'
            placed = map_place(variant)
            if placed:
                zone, area = placed
                if zone and zone in region_of:
                    return zone, (None if area == zone else area), 'map_place'
        if ': ' in label:
            _, suffix = label.split(': ', 1)
            candidates = [zone_name for zone_name in region_of
                          if zone_name.split(',')[0].strip().lower()
                          == suffix.strip().lower()]
            if len(candidates) == 1:
                return candidates[0], None, 'suffix'
        return None, None, None

    def qcat_zone(code):
        labels = enums_q.get(str(code)) or {}
        label = labels.get('en')
        if not label:
            return None, None
        zone, area = zone_of_label(label)
        return zone, area

    # ------------------------------------------------------------ source helpers
    def deed_blocks_and_did(did_value):
        key = _hex_ident(did_value)
        if not key:
            return []
        return list(did_blocks.get(key, ()))

    def block_area(block):
        value = landblocks.get(block)
        if value is None:
            return None
        return value

    def zones_for_blocks(blocks):
        zones, areas, area_ids = set(), set(), set()
        for block in blocks:
            aid = block_area(block)
            if aid is None:
                continue
            zone = zone_from_area_id(aid)
            if not zone:
                continue
            zones.add(zone)
            sub = subarea_from_area_id(aid, zone)
            if sub:
                key = register_area(zone, sub)
                if key:
                    areas.add(key)
            area_ids.add(_hex_ident(aid) or str(aid))
        return zones, areas, area_ids

    locations_by_id = defaultdict(list)
    for row in source.locations:
        locations_by_id[row.get('id')].append(row)

    def locations_for(ident):
        blocks = []
        for row in locations_by_id.get(ident, ()):
            position = row.get('position') or {}
            if position.get('block_x') is None:
                continue
            blocks.append((str(position.get('region')),
                           str(position.get('block_x')),
                           str(position.get('block_y'))))
        return blocks

    def one_spot(places):
        if not places or len({p[0] for p in places}) != 1:
            return None
        if max(p[1] for p in places) - min(p[1] for p in places) > 0.3 or \
                max(p[2] for p in places) - min(p[2] for p in places) > 0.3:
            return None
        return next(iter(places))

    # ------------------------------------------------------------ deed types
    deed_groups = load_deed_groups(Path(export_dir) / 'raw.jsonl')
    class_codes = load_class_codes(classes_path)
    quest_clusters = load_instance_quests(instance_finder_path)

    raw_quests = {entry['id']: entry for entry in source.quests}
    raw_deeds = {entry['id']: entry for entry in source.deeds}
    all_deed_ids = set(raw_deeds)
    all_quest_ids = set(raw_quests)

    # ------------------------------------------------------------ deeds: direct evidence
    direct_zones = {ident: set() for ident in all_deed_ids}
    direct_areas = {ident: set() for ident in all_deed_ids}
    direct_sources = {ident: set() for ident in all_deed_ids}
    deed_refs = {ident: set() for ident in all_deed_ids}

    def add_deed_source(ident, tag, zones, areas):
        if not zones and not areas:
            return
        direct_zones[ident] |= zones
        direct_areas[ident] |= areas
        direct_sources[ident].add(tag)

    for ident, entry in sorted(raw_deeds.items()):
        events = _events_of(entry)
        quest_refs, qcc_codes, geo_ids, div_codes, placed_dids = set(), set(), set(), set(), set()
        for event in events:
            complete = event.get('QuestEvent_QuestComplete')
            if isinstance(complete, int):
                target = _hex_ident(complete)
                if target in all_quest_ids:
                    quest_refs.add(target)
                elif target in all_deed_ids:
                    deed_refs[ident].add(target)
            qcc = event.get('QuestEvent_QuestCompleteCategory')
            if isinstance(qcc, int):
                qcc_codes.add(qcc)
            territory = event.get('QuestEvent_TerritoryDID')
            if isinstance(territory, int):
                geo_ids.add(territory)
            for key in ('QuestEvent_LandmarkDID', 'QuestEvent_MonsterDID',
                        'QuestEvent_ItemDID', 'QuestEvent_NPCTalk'):
                value = event.get(key)
                if isinstance(value, int):
                    placed_dids.add(value)
            for rule in event.get('QuestEvent_MonsterGenus_Array') or []:
                if isinstance(rule, dict):
                    if isinstance(rule.get('Quest_MonsterRegion'), int):
                        geo_ids.add(rule['Quest_MonsterRegion'])
                    if isinstance(rule.get('Quest_MonsterDivision'), int):
                        div_codes.add(rule['Quest_MonsterDivision'])

        for qid in sorted(quest_refs):
            place_info = quest_path_places.get(qid)
            if not place_info:
                continue
            zone, area = place_info
            if not zone:
                continue
            areas = set()
            if area:
                key = register_area(zone, area)
                if key:
                    areas.add(key)
            add_deed_source(ident, 'quest_ref:' + qid, {zone}, areas)

        for code in sorted(qcc_codes):
            zone, area = qcat_zone(code)
            if not zone:
                continue
            areas = set()
            if area:
                key = register_area(zone, area)
                if key:
                    areas.add(key)
            add_deed_source(ident, 'quest_category:' + str(code), {zone}, areas)

        for area_id in sorted(geo_ids):
            zone = zone_from_area_id(area_id)
            if not zone:
                continue
            areas = set()
            sub = subarea_from_area_id(area_id, zone)
            if sub:
                key = register_area(zone, sub)
                if key:
                    areas.add(key)
            add_deed_source(ident, 'geo_area:' + str(area_id), {zone}, areas)

        for code in sorted(div_codes):
            zone = MOB_DIVISIONS.get(str(code))
            if zone and zone in region_of:
                add_deed_source(ident, 'monster_division:' + str(code), {zone}, set())

        loc_zones, loc_areas, loc_ids = zones_for_blocks(locations_for(ident))
        for aid in sorted(loc_ids):
            if not loc_zones and not loc_areas:
                break
            add_deed_source(ident, 'locations:' + aid, loc_zones, loc_areas)

        did_zones, did_areas = set(), set()
        did_sources = []
        for did in sorted(placed_dids):
            zones, areas, _ = zones_for_blocks(deed_blocks_and_did(did))
            if zones or areas:
                did_zones |= zones
                did_areas |= areas
                did_sources.append('did_position:' + _hex_ident(did))
        for tag in did_sources:
            add_deed_source(ident, tag, did_zones, did_areas)

    # Deed references: fixed point over the whole deed id space (chains/meta deeds).
    deed_zones = {ident: set(zones) for ident, zones in direct_zones.items()}
    deed_areas = {ident: set(areas) for ident, areas in direct_areas.items()}
    deed_sources = {ident: set(sources) for ident, sources in direct_sources.items()}
    changed = True
    while changed:
        changed = False
        for ident in sorted(all_deed_ids):
            for ref in sorted(deed_refs[ident]):
                if ref not in all_deed_ids:
                    continue
                new_zones = deed_zones[ident] | deed_zones[ref]
                new_areas = deed_areas[ident] | deed_areas[ref]
                if new_zones != deed_zones[ident] or new_areas != deed_areas[ident]:
                    deed_zones[ident] = new_zones
                    deed_areas[ident] = new_areas
                    deed_sources[ident].add('deed_ref:' + ref)
                    changed = True

    deed_fields = {}
    for ident, entry in raw_deeds.items():
        props = entry.get('properties') or {}
        category = props.get('Accomplishment_Category')
        type_info = DEED_TYPES.get(str(category))
        fields = {}
        path_place = deed_path_places.get(ident)
        if path_place:
            zone, area = path_place
            zones = {zone} if zone else set()
            areas = set()
            sources = set()
            if zone:
                sources.add('path:' + zone_key(zone))
            if area:
                key = register_area(zone, area)
                if key:
                    areas.add(key)
                    sources.add('path:' + key)
        else:
            zones = set(deed_zones.get(ident, set()))
            areas = set(deed_areas.get(ident, set()))
            sources = set(deed_sources.get(ident, set()))
        regions = sorted({region_key(zone) for zone in zones if region_key(zone)})
        fields['regions'] = regions
        fields['zones'] = sorted(zone_key(zone) for zone in zones if zone in region_of)
        fields['areas'] = sorted(areas)
        fields['place_sources'] = sorted(sources)
        if type_info:
            fields['type'] = type_info[0]
            if type_info[1]:
                fields['class'] = type_info[1]
        else:
            fields['type'] = 'other'
        ui_filter = props.get('Accomplishment_UIFilter')
        if ui_filter is not None and str(ui_filter) in DEED_FILTERS:
            fields['deed_filter'] = DEED_FILTERS[str(ui_filter)]
        tab = props.get('Accomplishment_UITab')
        if isinstance(tab, int):
            fields['deed_tab'] = tab
            if tab in deed_groups:
                fields['deed_group'] = deed_groups[tab]
        min_level = props.get('Accomplishment_MinLevelToStart')
        if isinstance(min_level, int) and not isinstance(min_level, bool):
            fields['min_level'] = min_level
        deed_fields[ident] = fields

    # ------------------------------------------------------------ quests
    def event_of_world_event(world_event_id):
        return WORLD_EVENT_EVENTS.get(str(world_event_id))

    def quest_world_event_ids(entry):
        props = entry.get('properties') or {}
        blob = props.get('DefaultPermissionBlobStruct') or {}
        ids = set()
        for key in ('Usage_WorldEvent_AllConditionList',
                    'Usage_WorldEvent_AnyConditionList'):
            for condition in blob.get(key) or []:
                if isinstance(condition, dict):
                    value = condition.get('WorldEvent_WorldEvent')
                    if isinstance(value, int):
                        ids.add(value)
        for event in _events_of(entry):
            value = event.get('QuestEvent_WorldEvent')
            if isinstance(value, int):
                ids.add(value)
        return sorted(ids)

    def topic_for(label, world_event_ids):
        if label in CLASS_CATEGORIES:
            return 'class'
        if label in ORIGIN_CATEGORIES:
            return 'origin'
        names = {WORLD_EVENT_EVENTS.get(str(i)) for i in world_event_ids}
        # The topic rule matches festival activation property names in the
        # client's world-event table, including the 8 quests whose only
        # festival evidence is a world-event condition outside the category.
        from_topic_event = bool(set(world_event_ids) & TOPIC_WORLD_EVENTS)
        if label in FESTIVAL_CATEGORIES or from_topic_event:
            return 'event'
        if (label or '').startswith('Epic -') or label in EPIC_CATEGORIES:
            return 'epic'
        if (label or '').startswith('Mission'):
            return 'mission'
        if (label or '').startswith(('Craft', 'Crafting', 'Handwerks')):
            return 'craft'
        if label == 'Task':
            return 'task'
        if label == 'Delving':
            return 'delving'
        if label in {'Neighbour', 'Neighbours'}:
            return 'neighbour'
        if (label or '').startswith(('Skirmish', 'Epic Battles', 'Dungeons',
                                     'Legendary', 'Raid:', 'The Road to Erebor',
                                     'In Their Absence', 'The Battle of Pelennor')) \
                or any(word in (label or '') for word in INSTANCE_WORDS):
            return 'instance'
        if (label or '').startswith('Allegiance') or 'Allegiance Quests' in (label or ''):
            return 'allegiance'
        if label == 'Housing':
            return 'housing'
        if label == 'Special':
            return 'special'
        if label == 'Reputation':
            return 'reputation'
        return 'regional'

    def quest_position_evidence(ident):
        """Giver block first, then the quest's location rows (all must agree)."""
        npc = giver_of.get(ident)
        if npc and one_spot(did_places.get(npc)) is not None:
            zones, areas, area_ids = zones_for_blocks(list(did_blocks.get(npc, ())))
            if len(zones) == 1:
                return zones, areas, {'did_position:' + npc}
        blocks = locations_for(ident)
        zones, areas, area_ids = zones_for_blocks(blocks)
        if len(zones) == 1:
            sources = {'locations:' + aid for aid in area_ids}
            return zones, areas, sources
        return set(), set(), set()

    quest_fields = {}
    for entry in source.quests:
        ident = entry['id']
        props = entry.get('properties') or {}
        category_code = props.get('Quest_Category')
        label = ((enums_q.get(str(category_code)) or {}).get('en')) if \
            category_code is not None else None
        world_event_ids = quest_world_event_ids(entry)

        fields = {}
        fields['category_id'] = category_code
        effective_label = quest_path_labels.get(ident, label or '')
        fields['topic'] = topic_for(effective_label, world_event_ids)

        origin = ORIGIN_CATEGORIES.get(label) if label else None
        if origin:
            fields['origin'] = origin

        classes = set()
        if label in CLASS_CATEGORIES:
            classes.add(label)
        blob = props.get('DefaultPermissionBlobStruct') or {}
        for code in blob.get('Usage_RequiredClassList') or []:
            try:
                code = int(code)
            except (TypeError, ValueError):
                continue
            mapped = class_codes.get(code)
            if mapped:
                classes.add(mapped)
        if classes:
            fields['class'] = sorted(classes)

        category_event = QUEST_CATEGORY_EVENTS.get(label) if label else None
        world_events = {event_of_world_event(i) for i in world_event_ids
                        if event_of_world_event(i)}
        event = None
        if category_event:
            event = category_event
        elif label == 'Festival':
            # The generic Festival category names no specific feast; only a
            # world-event condition can name one.
            if len(world_events) == 1:
                event = next(iter(world_events))
        elif len(world_events) == 1:
            event = next(iter(world_events))
        elif len(world_events) > 1:
            event = sorted(world_events)[0]
        if event:
            fields['event'] = event
            # A concrete evidenced event wins the single topic bucket; the
            # path-category rule above must never leave an event quest as
            # regional/craft (e.g. Frostbluff Yule or Thorin's Hall craft events).
            fields['topic'] = 'event'
        if world_event_ids:
            fields['world_event_ids'] = world_event_ids

        zones, areas, sources = set(), set(), set()
        path_place = quest_path_places.get(ident)
        if path_place and path_place[0] in region_of:
            # The catalogue path already carries a place for this entry: keep
            # that place and name the evidence that produced it.  Additional
            # evidence cannot override it with a broader alias or another cluster.
            path_zone, path_area = path_place
            zones.add(path_zone)
            path_area_key = None
            if path_area:
                path_area_key = register_area(path_zone, path_area)
                if path_area_key:
                    areas.add(path_area_key)
            evidence_sources = set()
            evidence_areas = set()
            cz, ca, _ = category_place(label)
            if cz == path_zone:
                if category_code is not None:
                    evidence_sources.add('quest_category:' + str(category_code))
                else:
                    evidence_sources.add('quest_category:' + str(label or ''))
                if ca:
                    key = register_area(cz, ca)
                    if key:
                        evidence_areas.add(key)
            else:
                pos_zones, pos_areas, pos_sources = quest_position_evidence(ident)
                if pos_zones == {path_zone}:
                    evidence_sources |= pos_sources
                    evidence_areas |= pos_areas
            if not evidence_sources:
                evidence_sources.add('path:' + zone_key(path_zone))
            areas |= evidence_areas
            sources |= evidence_sources
            if path_area_key and path_area_key not in evidence_areas:
                sources.add('path:' + path_area_key)
        else:
            zone, area, _ = category_place(label)
            if zone and zone in region_of:
                zones.add(zone)
                if area:
                    key = register_area(zone, area)
                    if key:
                        areas.add(key)
                if category_code is not None:
                    sources.add('quest_category:' + str(category_code))
                else:
                    sources.add('quest_category:' + str(label or ''))
            elif label in QUEST_CATEGORY_ALIASES:
                alias_zone = QUEST_CATEGORY_ALIASES[label]
                if alias_zone in region_of:
                    zones.add(alias_zone)
                    sources.add('quest_category_alias:' + label)

            if not zones:
                cluster_sources = set()
                cluster_zones, cluster_areas = set(), set()
                for cluster_id, cluster_label in sorted(quest_clusters.get(ident, ())):
                    cz, ca, _ = category_place(cluster_label)
                    if cz and cz in region_of:
                        cluster_zones.add(cz)
                        if ca:
                            key = register_area(cz, ca)
                            if key:
                                cluster_areas.add(key)
                        cluster_sources.add('instance_cluster:' + str(cluster_id))
                if cluster_zones:
                    zones |= cluster_zones
                    areas |= cluster_areas
                    sources |= cluster_sources
                else:
                    pos_zones, pos_areas, pos_sources = quest_position_evidence(ident)
                    if pos_zones:
                        zones |= pos_zones
                        areas |= pos_areas
                        sources |= pos_sources

        regions = sorted({region_key(zone) for zone in zones if region_key(zone)})
        fields['regions'] = regions
        fields['zones'] = sorted(zone_key(zone) for zone in zones if zone in region_of)
        fields['areas'] = sorted(areas)
        fields['place_sources'] = sorted(sources)
        quest_fields[ident] = fields

    return {'deeds': deed_fields, 'quests': quest_fields,
            'area_labels': extra_area_labels}
