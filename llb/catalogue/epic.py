"""Epic story chains, chapter stations and variants from client quest data.

The client files the epic story into ``QuestCategory`` labels (``Epic - Vol. III,
Book 4: Rise of Isengard``, ``Before the Shadow, Book 1``, ``The Black Book of
Mordor`` …), links chapters with ``Quest_NextQuest`` and prerequisite quests,
and marks instance parts with ``Quest_IsInstanceQuest`` /
``Quest_ContainsInstanceQuest``.  It has no explicit object for a "chapter
station": the UI shows one chapter step even when the client holds several
quests for it (class/race variants, solo/group variants, parts of one chapter,
an instance part, old and new quest ids, mutually exclusive choices).

This module derives that model once, from the client data alone, and writes it
into the catalogue:

* chain → book → station → quests, with a global station order per chain;
* a chapter station is one unit: all quests sharing the same chapter key in the
  same book belong to it, and any completed member fulfils the station;
* side content stays explicit and never becomes a station: optional errands
  that require a chapter *underway* (not completed), Chronicles, Expeditions,
  Interludes, Afterwords/Epilogues, repeatable quests, intro/skip-intro quests
  and unmatched instances;
* prologue stations are part of the chain but do not count as book progress;
* old unnumbered prologue branches (several race-specific intro chains without
  chapter numbers) stay side content rather than inventing an order;
* unnumbered mutually exclusive choices that sit in the main chain between two
  numbered chapters (for example Vol. III Book 1 "Halros Should Go/Stay") become
  one alternative station of their own;
* completion of a station implies completion of the earlier stations of the
  same linear chain (``implies`` holds the station ids transitively).  The graph
  is derived from the client links, not from the chapter number alone: parallel
  branches (Vol. I Book 3 Chapters 4-6), optional off-spine chapters (Black Book
  3.2/3.3) and such choices never become silent mandatory edges for a sibling;
  a fresh book/arc block without a link inherits the preceding canonical chain;
* Before the Shadow is marked as a starting epic (``start``).

Raw quest fields (``next_quest``, ``previous_quests``, requirements) are never
changed: ``pq`` contains alternative variants and is not a prerequisite list.
The output fields are documented in ``docs/catalogue-epic.md``.
"""
from __future__ import annotations

import re
from collections import defaultdict, deque

COMPLETED = 0x30000000

# QuestCategory English labels that are epic story categories.
STORY_ARCS = {
    'The Black Book of Mordor': ('epic:black-book', 7),
    'The Legacy of Durin and the Trials of the Dwarves': ('epic:legacy-of-durin', 8),
    'The Song of Waves and Wind': ('epic:song-of-waves-and-wind', 9),
    '...and the Verses of Victory': ('epic:verses-of-victory', 10),
}
SHADOW_PREFIX = 'Before the Shadow'
VOLUME = re.compile(r'^Epic - Vol\. ([IVX]+)(?:,\s*(.*))?$')

UNIT_PREFIX = re.compile(
    r'^(?:Book|Volume|Buch|Livre)\s+[IVXLC0-9]+\s*(?:[,:]\s*|-+\s*|$)', re.I)
CHAPTER = re.compile(
    r'^(?:Prologue\s*,\s*)?(?:Chapter|Kapitel|Chapitre)\s+(\d+)(?:\.(\d+))?\b', re.I)
FOREWORD = re.compile(r'^(?:Foreword|Vorwort|Avant-propos)\b', re.I)
VOLUME_PROLOGUE = re.compile(
    r'^Volume\s+[IVXLC0-9]+\s*,\s*Prologue\b', re.I)
SIDE_PREFIX = re.compile(
    r'^(?:\d+\.\s*)?(?:Chronik|Chronicle|Chronique|Expedition|Expédition|'
    r'Interlude|Zwischenspiel|Replay|Repeat|Répétition|Storied Tales?|'
    r'Black Sails|Shades in the Swamp|The Crew|The Isles|The City|'
    r'Desperate Battle|Guard Duty|Mûlazar|Emissaries|Skip Introduction|'
    r'Afterword|Epilogue|Épilogue)\b', re.I)
INSTANCE_PREFIX = re.compile(r'^(?:Solo\s+)?Instance\s*:\s*', re.I)
VARIANT_MARK = re.compile(
    r'\((?:Solo|Group|Fellowship|Gefährten|Gruppe|Petite\s+Communauté)\)', re.I)
ALT_PREFIX = 'alt-'

ROMAN = {'I': 1, 'II': 2, 'III': 3, 'IV': 4, 'V': 5, 'VI': 6,
         'VII': 7, 'VIII': 8, 'IX': 9, 'X': 10}


def _clean_title(value):
    text = str(value or '').replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', text).strip()


def _title_text(record):
    title = record.get('title') or {}
    texts = title.get('texts') or {}
    return _clean_title(texts.get('en') or title.get('value') or '')


def is_epic_category(label):
    return bool(label) and (
        label.startswith('Epic - Vol.') or label.startswith(SHADOW_PREFIX)
        or label in STORY_ARCS)


def _parse_category(label):
    """-> (chain, book, book_kind, book_order, chain_order, start) or None."""
    if not label:
        return None
    match = VOLUME.match(label)
    if match:
        roman, rest = match.group(1), (match.group(2) or '').strip()
        number = ROMAN.get(roman)
        if number is None:
            return None
        chain = 'epic:vol%d' % number
        if not rest or rest.startswith('Prologue'):
            return chain, 'prologue', 'prologue', 0, number, False
        book = re.match(r'^Book\s+(\d+)', rest)
        if book:
            order = int(book.group(1))
            return chain, 'book-%d' % order, 'book', order, number, False
        if rest.startswith('Interlude'):
            return chain, 'interlude', 'interlude', 50, number, False
        if rest.startswith('Epilogue'):
            return chain, 'epilogue', 'epilogue', 99, number, False
        slug = re.sub(r'[^a-z0-9]+', '-', rest.lower()).strip('-') or 'other'
        return chain, slug, 'other', 60, number, False
    if label.startswith(SHADOW_PREFIX):
        chain = 'epic:before-the-shadow'
        part = label.split(', ', 1)[1].strip() if ', ' in label else label
        if part == 'Prologue':
            return chain, 'prologue', 'prologue', 0, 6, True
        if part.startswith('Book '):
            number = int(re.search(r'\d+', part).group(0))
            return chain, 'book-%d' % number, 'book', number, 6, True
        if part == 'Afterword':
            return chain, 'afterword', 'afterword', 99, 6, True
        slug = re.sub(r'[^a-z0-9]+', '-', part.lower()).strip('-') or 'other'
        return chain, slug, 'other', 60, 6, True
    if label in STORY_ARCS:
        chain, order = STORY_ARCS[label]
        return chain, 'book', 'arc', 1, order, False
    return None


def _station_key(title):
    """-> (key, kind) for a chapter/foreword/prologue key, or (None, None)."""
    text = _clean_title(title)
    if not text:
        return None, None
    if SIDE_PREFIX.match(text):
        return None, None
    if VOLUME_PROLOGUE.match(text):
        return 'prologue', 'prologue'
    stripped = UNIT_PREFIX.sub('', text).strip()
    match = CHAPTER.match(text) or CHAPTER.match(stripped)
    if match:
        key = match.group(1) + ('.' + match.group(2) if match.group(2) else '')
        return key, 'chapter'
    if FOREWORD.match(text) or FOREWORD.match(stripped):
        return 'foreword', 'foreword'
    return None, None


def _key_parts(key):
    if key in ('foreword', 'prologue'):
        return []
    return [int(part) for part in str(key).split('.') if part.isdigit()]


def _key_rank(key):
    if key == 'foreword':
        return (0, 0, 0, 0)
    if key == 'prologue':
        return (0, 1, 0, 0)
    parts = _key_parts(key) or [0]
    padded = (parts + [0, 0, 0])[:3]
    return (1, padded[0], padded[1], 0)


def _station_rank(station):
    key = station['chapter']
    if key.startswith(ALT_PREFIX) and station.get('alt_after') is not None:
        after = _key_parts(station['alt_after'])
        if after:
            padded = (after + [0, 0, 0])[:3]
            return (1, padded[0], padded[1], 999)
    return _key_rank(key)


def _ident(value):
    if value is None:
        return None
    try:
        return '%08X' % (int(value) & 0xffffffff)
    except (TypeError, ValueError):
        return None


def _requirements(blob, key):
    out = []
    for row in blob.get(key) or []:
        if not isinstance(row, dict):
            continue
        target = _ident(row.get('Usage_QuestID'))
        if target is None:
            continue
        operator = row.get('Usage_Operator')
        status = row.get('Usage_QuestStatus')
        out.append({
            'operator': operator,
            'id': target,
            'status': status,
            'completed': (operator == 3 and status == COMPLETED),
        })
    return out


def _normalise(text):
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9äöüßâêîôûéèêëàçñ ]+', ' ',
                                      text.lower())).strip()


def _side_kind(quest):
    """Side-content category for a quest that is not a station member."""
    title = quest['title']
    if quest['optional']:
        return 'optional'
    if re.match(r'^Skip Introduction\b', title, re.I):
        return 'skip_intro'
    if re.search(r'\bDNT\b', title) or 'HIDING CONTENT' in title.upper():
        return 'placeholder'
    if quest['book_kind'] == 'prologue':
        if quest['start']:
            return 'intro'
        return 'prologue'
    if re.match(r'^(?:Introduction|A Larger World|Humble Beginnings)\b', title, re.I):
        return 'intro'
    if (re.match(r'^(?:\d+\.\s*)?(?:Interlude|Zwischenspiel)\b', title, re.I)
            or quest['book_kind'] == 'interlude'):
        return 'interlude'
    if re.match(r'^Chronicle\b', title, re.I):
        return 'chronicle'
    if re.match(r'^Expedition\b', title, re.I):
        return 'expedition'
    if (re.match(r'^(?:Replay|Repeat|Répétition|Wiederholung|Storied Tales?)\b',
                 title, re.I) or quest['max_times'] is not None):
        return 'repeatable'
    if (re.match(r'^(?:Epilogue|Épilogue)\b', title, re.I)
            or 'Epilogue' in title or quest['book_kind'] == 'epilogue'):
        return 'epilogue'
    if re.match(r'^Afterword\b', title, re.I) or quest['book_kind'] == 'afterword':
        return 'afterword'
    if quest['instance'] or re.match(r'^(?:Solo\s+)?Instance\b', title, re.I):
        return 'instance'
    return 'side'


def _title_variant_base(title):
    return VARIANT_MARK.sub('', _clean_title(title))


def _alternative_choices(rows, by_id, station_map):
    """Lift unnumbered main-chain choices into alternative stations.

    A few epic choices have no chapter number in their title: Vol. III Book 1
    offers "Halros Should Go" and "Halros Should Stay" between Chapter 4 and
    Chapter 5; both exclude each other, both are demanded (OR) by the next
    chapter and both require the previous chapter.  Such a group is one
    station, not side content and not two mandatory steps.  Side-prefixed
    series (The Isles, The City, The Crew …) and instances stay side content.
    """
    member_station = {}
    for station in station_map.values():
        for member in station['members']:
            member_station[member] = station['id']
    candidates = {
        row['id'] for row in rows
        if row['role'] == 'side' and row['side_kind'] == 'side'
        and not row['instance'] and not SIDE_PREFIX.match(row['title'])
    }
    if not candidates:
        return
    required_by = defaultdict(set)
    for station in list(station_map.values()):
        for member in station['members']:
            row = by_id[member]
            for requirement in row['req'] + row['or']:
                if (requirement['operator'] == 3
                        and requirement['status'] == COMPLETED
                        and requirement['id'] in candidates):
                    required_by[requirement['id']].add(station['id'])
    candidates = {ident for ident in candidates if required_by.get(ident)}
    if not candidates:
        return

    parent = {ident: ident for ident in candidates}

    def find(ident):
        while parent[ident] != ident:
            parent[ident] = parent[parent[ident]]
            ident = parent[ident]
        return ident

    def union(one, other):
        if one not in parent or other not in parent:
            return
        a, b = find(one), find(other)
        if a != b:
            parent[b] = a

    for ident in candidates:
        row = by_id[ident]
        for other in row['excl']:
            if other in candidates and ident in by_id[other]['excl']:
                union(ident, other)
        target = row['next']
        if target in member_station:
            for other in candidates:
                if other != ident and by_id[other]['next'] == target \
                        and required_by[ident] == required_by[other]:
                    union(ident, other)

    groups = defaultdict(list)
    for ident in sorted(candidates):
        groups[find(ident)].append(ident)

    used_keys = set()
    for members in groups.values():
        if len(members) < 2:
            continue
        success = set()
        for ident in members:
            success.update(required_by[ident])
            if by_id[ident]['next'] in member_station:
                success.add(member_station[by_id[ident]['next']])
        previous = set()
        for ident in members:
            row = by_id[ident]
            for requirement in row['req'] + row['or']:
                if requirement['operator'] == 3:
                    target = requirement['id']
                    if target in member_station:
                        previous.add(member_station[target])
        success = {sid for sid in success if sid not in previous}
        if len(previous) != 1 or len(success) != 1:
            # Ambiguous links do not become invented stations.
            continue
        prev_station = station_map[next(iter(previous))]
        next_station = station_map[next(iter(success))]
        if prev_station['chain'] != next_station['chain'] \
                or prev_station['book'] != next_station['book']:
            continue
        after_key = prev_station['chapter']
        base = '%s%s-%s' % (ALT_PREFIX, after_key,
                            next_station['chapter'].replace('.', '-'))
        key = base
        suffix = 2
        while key in used_keys or key in {
                st['chapter'] for st in station_map.values()
                if st['chain'] == prev_station['chain']
                and st['book'] == prev_station['book']}:
            key = '%s-%d' % (base, suffix)
            suffix += 1
        used_keys.add(key)
        station_id = '%s:%s:%s' % (prev_station['chain'], prev_station['book'], key)
        station_map[station_id] = {
            'id': station_id, 'chain': prev_station['chain'],
            'book': prev_station['book'], 'book_order': prev_station['book_order'],
            'book_kind': prev_station['book_kind'], 'chapter': key,
            'members': set(members), 'alt_after': after_key,
            'key_kind': 'alternative',
        }
        for ident in members:
            row = by_id[ident]
            row['role'] = 'chapter'
            row['chapter'] = key
            row['key_kind'] = 'alternative'
            row['side_kind'] = None


def build_epic(records, enums):
    """Derive the epic chain model from the raw client quest records.

    ``records`` is the export's quest list, ``enums`` the enum dump with
    ``QuestCategory``.  Returns ``{'quests': {id: epic field dict},
    'chains': [chain metadata], 'stations': {station id: metadata}}``.  Nothing
    is invented where the client holds no epic quest; non-epic quests get no
    entry at all.
    """
    categories = (enums.get('QuestCategory') or {}) if isinstance(enums, dict) else {}
    rows = []
    for record in records:
        props = record.get('properties') or {}
        code = props.get('Quest_Category')
        label = ((categories.get(str(code)) or {}).get('en')
                 if code is not None else None)
        if not is_epic_category(label):
            continue
        info = _parse_category(label)
        if info is None:
            continue
        chain, book, book_kind, book_order, chain_order, start = info
        blob = props.get('DefaultPermissionBlobStruct') or {}
        req = _requirements(blob, 'Usage_QuestRequirements')
        either = _requirements(blob, 'Usage_QuestRequirements_OrList')
        next_id = _ident(props.get('Quest_NextQuest'))
        title = _title_text(record)
        rows.append({
            'id': str(record.get('id') or '').upper(),
            'title': title,
            'category': label,
            'chain': chain,
            'book': book,
            'book_kind': book_kind,
            'book_order': book_order,
            'chain_order': chain_order,
            'start': start,
            'next': next_id,
            'req': req,
            'or': either,
            'instance': props.get('Quest_IsInstanceQuest') == 1,
            'contains_instance': props.get('Quest_ContainsInstanceQuest') == 1,
            'max_times': (props.get('Quest_MaxTimesCompletable')
                          if isinstance(props.get('Quest_MaxTimesCompletable'), int)
                          and props.get('Quest_MaxTimesCompletable') not in (0, 1)
                          else None),
            'session': props.get('Quest_IsSessionQuest') == 1,
            'optional': False,
            'role': None,
            'side_kind': None,
            'station': None,
            'order': None,
            'chapter': None,
            'key_kind': None,
        })
    by_id = {row['id']: row for row in rows}
    if not rows:
        return {'quests': {}, 'chains': [], 'stations': {}}

    referenced_completed = set()
    next_targets = set()
    for row in rows:
        row['req_completed'] = [x['id'] for x in row['req']
                                if x['completed'] and x['id'] in by_id]
        row['or_completed'] = [x['id'] for x in row['or']
                               if x['completed'] and x['id'] in by_id]
        row['excl'] = [x['id'] for x in row['req']
                       if x['operator'] == 2
                       and x['status'] == COMPLETED and x['id'] in by_id]
        row['noncompleted_deps'] = [
            x['id'] for x in row['req'] + row['or']
            if x['id'] in by_id and not x['completed'] and x['operator'] != 2]
        referenced_completed.update(row['req_completed'])
        referenced_completed.update(row['or_completed'])
        if row['next'] in by_id:
            next_targets.add(row['next'])
    excluded_by = defaultdict(set)
    for row in rows:
        for target in row['excl']:
            excluded_by[target].add(row['id'])

    # 1. Chapter/foreword keys first, without optional side errands.
    for row in rows:
        if row['instance'] or row['max_times'] is not None:
            continue
        key, kind = _station_key(row['title'])
        row['chapter'], row['key_kind'] = (key, kind) if key else (None, None)

    for row in rows:
        if row['instance'] or row['chapter'] is None:
            continue
        row['optional'] = (
            row['key_kind'] == 'chapter'
            and bool(row['noncompleted_deps'])
            and not row['next']
            and row['id'] not in referenced_completed
            and row['id'] not in next_targets
            and not row['excl'] and not excluded_by.get(row['id']))
        if row['optional']:
            row['role'] = 'side'
            row['side_kind'] = 'optional'
            row['chapter'] = None

    # 2. Forewords are the book introduction when they connect to a main
    #    chapter (directly or as its prerequisite); standalone foreword chains
    #    (e.g. Vol. II Book 9 war efforts) stay side content.
    main_chapters = {row['id'] for row in rows
                     if row['chapter'] and row['key_kind'] == 'chapter'}
    links_of = {}
    for row in rows:
        links_of[row['id']] = set(
            ([row['next']] if row['next'] in by_id else [])
            + row['req_completed'] + row['or_completed'] + row['excl']
            + [x['id'] for x in row['req'] + row['or'] if x['id'] in by_id])
    linked_to_main = set()
    for row in rows:
        if main_chapters & links_of.get(row['id'], set()):
            linked_to_main.add(row['id'])
        for target in links_of.get(row['id'], set()):
            if target in main_chapters and row['id'] in links_of.get(target, set()):
                linked_to_main.add(row['id'])
    for row in rows:
        if row['instance'] or not row['chapter']:
            continue
        if row['key_kind'] == 'foreword' and row['book_kind'] == 'prologue':
            row['chapter'] = None
        elif row['key_kind'] == 'foreword' and row['id'] not in linked_to_main:
            row['chapter'] = None
        if row['chapter'] is not None:
            row['role'] = 'chapter'

    # 3. Side content.
    for row in rows:
        if row['role'] or row['instance']:
            continue
        row['role'] = 'side'
        row['side_kind'] = _side_kind(row)

    # 4. Stations: same chapter key within the same book is one station.
    station_map = {}
    for row in rows:
        if row['role'] != 'chapter':
            continue
        sid = '%s:%s:%s' % (row['chain'], row['book'], row['chapter'])
        if sid not in station_map:
            station_map[sid] = {
                'id': sid, 'chain': row['chain'], 'book': row['book'],
                'book_order': row['book_order'], 'book_kind': row['book_kind'],
                'chapter': row['chapter'], 'members': set(),
                'key_kind': row['key_kind'], 'alt_after': None,
            }
        station_map[sid]['members'].add(row['id'])

    # 4b. Unnumbered main-chain choices become their own station.
    _alternative_choices(rows, by_id, station_map)

    # 5. Instance parts: a unique title match in the same book and chain joins
    #    the station; side-prefixed instances and ambiguous/unmatched ones stay
    #    side content.
    short_title = lambda text: _normalise(VARIANT_MARK.sub('', text))
    station_members = {sid: sorted(st['members'])
                       for sid, st in station_map.items()}
    for row in rows:
        if not row['instance']:
            continue
        if SIDE_PREFIX.match(row['title']):
            row['role'] = 'side'
            row['side_kind'] = _side_kind(row)
            continue
        short = INSTANCE_PREFIX.sub('', row['title']).strip()
        target = short_title(short)
        candidates = []
        if target:
            for sid, members in station_members.items():
                station = station_map[sid]
                if station['chain'] != row['chain'] or station['book'] != row['book']:
                    continue
                for member_id in members:
                    member = by_id[member_id]
                    if not member['title']:
                        continue
                    candidate = short_title(member['title'])
                    if candidate.endswith(target) or target.endswith(
                            short_title(member['title'].split(':', 1)[-1])):
                        candidates.append(sid)
                        break
        candidates = sorted(set(candidates))
        if len(candidates) == 1:
            station_map[candidates[0]]['members'].add(row['id'])
            row['role'] = 'instance'
        else:
            row['role'] = 'side'
            row['side_kind'] = _side_kind(row)

    # 6. Books, station order and the global order per chain.
    books = defaultdict(dict)
    for row in rows:
        books[row['chain']].setdefault(row['book'], {
            'id': '%s:%s' % (row['chain'], row['book']),
            'name': row['book'],
            'order': row['book_order'], 'kind': row['book_kind'],
            'station_ids': [],
        })
    by_book = defaultdict(list)
    for station in station_map.values():
        by_book[(station['chain'], station['book'])].append(station)
    chains = {}
    for chain in sorted(books, key=lambda c: next(
            r['chain_order'] for r in rows if r['chain'] == c)):
        chain_order = next(r['chain_order'] for r in rows if r['chain'] == chain)
        start = any(r['start'] for r in rows if r['chain'] == chain)
        book_list = sorted(books[chain].values(), key=lambda b: (b['order'], b['id']))
        ordered_stations = []
        for book in book_list:
            stations = by_book.get((chain, book['name']), [])
            stations.sort(key=lambda s: (_station_rank(s), s['id']))
            book['stations'] = [s['id'] for s in stations]
            ordered_stations.extend(stations)
        for order, station in enumerate(ordered_stations, 1):
            station['order'] = order
            for member_id in station['members']:
                row = by_id[member_id]
                row['station'] = station['id']
                row['order'] = order
        chains[chain] = {
            'id': chain,
            'order': chain_order,
            'start': start,
            'books': book_list,
            'stations': ordered_stations,
        }

    # 7. Dependency graph for honest implications.  A link is a client
    #    prerequisite (operator 3, any status: underway links the Halros choice
    #    and the optional Black Book branch to their chapter) or a next link.
    #    Exclusions (operator 2) are not prerequisites.  Side quests act as
    #    pass-through nodes so an Interlude that gates the next chapter still
    #    links the station before it to the station after it.
    preds = defaultdict(set)
    for row in rows:
        if row['next'] in by_id and row['next'] != row['id']:
            preds[row['next']].add(row['id'])
        for requirement in row['req'] + row['or']:
            if requirement['operator'] == 3:
                target = requirement['id']
                if target in by_id and target != row['id']:
                    preds[row['id']].add(target)

    member_station = {}
    for station in station_map.values():
        for member_id in station['members']:
            member_station[member_id] = station['id']

    def station_ancestors(station_id):
        station = station_map[station_id]
        seen = set()
        queue = deque(station['members'])
        ancestors = set()
        while queue:
            quest_id = queue.popleft()
            if quest_id in seen:
                continue
            seen.add(quest_id)
            for previous in preds.get(quest_id, ()):
                row = by_id.get(previous)
                if row is None or row['chain'] != station['chain']:
                    continue
                previous_station = member_station.get(previous)
                if previous_station and previous_station != station_id:
                    ancestors.add(previous_station)
                queue.append(previous)
        return ancestors

    implies_by_station = {}
    for chain in chains.values():
        ordered = chain['stations']
        seen_order = {station['id']: station['order'] for station in ordered}
        for station in ordered:
            sid = station['id']
            earlier = [other['id'] for other in ordered
                       if other['order'] < station['order']]
            ancestors = station_ancestors(sid)
            bad = [a for a in ancestors
                   if seen_order.get(a, -1) >= station['order']]
            if bad:
                raise ValueError('epic dependency points forward: %s -> %s'
                                 % (sid, sorted(bad)))
            if not ancestors:
                implied = set(earlier)
            else:
                implied = set(ancestors)
                for other in ancestors:
                    implied.update(implies_by_station.get(other, ()))
            implies_by_station[sid] = [
                other['id'] for other in ordered if other['id'] in implied]

    # 8. Fields per quest.
    epic_quests = {}
    for chain in chains.values():
        for station in chain['stations']:
            members = sorted(station['members'])
            variants = {member: [other for other in members if other != member]
                        for member in members}
            implies = implies_by_station[station['id']]
            for member_id in members:
                row = by_id[member_id]
                fields = {
                    'chain': row['chain'],
                    'chain_order': row['chain_order'],
                    'book': '%s:%s' % (row['chain'], row['book']),
                    'book_order': row['book_order'],
                    'book_kind': row['book_kind'],
                    'role': row['role'],
                    'station': station['id'],
                    'chapter': station['chapter'],
                    'order': station['order'],
                    'counts_progress': station['book_kind'] != 'prologue',
                }
                if row['start']:
                    fields['start'] = True
                if variants[member_id]:
                    fields['variants'] = variants[member_id]
                if implies:
                    fields['implies'] = implies
                epic_quests[member_id] = fields
        # Side quests carry the chain/book context but no station.
        for row in rows:
            if row['chain'] != chain['id'] or row['id'] in epic_quests:
                continue
            fields = {
                'chain': row['chain'],
                'chain_order': row['chain_order'],
                'book': '%s:%s' % (row['chain'], row['book']),
                'book_order': row['book_order'],
                'book_kind': row['book_kind'],
                'role': 'side',
                'side_kind': row['side_kind'] or 'side',
                'counts_progress': False,
            }
            if row['start']:
                fields['start'] = True
            epic_quests[row['id']] = fields

    _validate(chains, station_map, epic_quests, implies_by_station)
    chain_list = []
    for chain in sorted(chains.values(), key=lambda c: (c['order'], c['id'])):
        chain_list.append({
            'id': chain['id'],
            'order': chain['order'],
            'start': chain['start'],
            'books': [{
                'id': book['id'],
                'order': book['order'],
                'kind': book['kind'],
                'stations': book['stations'],
            } for book in chain['books']],
        })
    station_info = {}
    for chain in chains.values():
        for station in sorted(chain['stations'], key=lambda s: s['order']):
            station_info[station['id']] = {
                'id': station['id'],
                'chain': station['chain'],
                'chain_order': chain['order'],
                'book': '%s:%s' % (station['chain'], station['book']),
                'book_order': station['book_order'],
                'book_kind': station['book_kind'],
                'chapter': station['chapter'],
                'kind': station.get('key_kind') or 'chapter',
                'order': station['order'],
                'members': sorted(station['members']),
                'implies': list(implies_by_station[station['id']]),
                'counts_progress': station['book_kind'] != 'prologue',
            }
    return {'quests': epic_quests, 'chains': chain_list, 'stations': station_info}


def _validate(chains, station_map, epic_quests, implies_by_station):
    """Internal invariants; a violation would mean a broken chain model."""
    for chain in chains.values():
        station_ids = [s['id'] for s in chain['stations']]
        if len(station_ids) != len(set(station_ids)):
            raise ValueError('duplicate epic station in %s' % chain['id'])
        orders = [s['order'] for s in chain['stations']]
        if orders != list(range(1, len(orders) + 1)):
            raise ValueError('non-contiguous epic station order in %s' % chain['id'])
        seen = set()
        for station in chain['stations']:
            sid = station['id']
            expected_earlier = [s['id'] for s in chain['stations']
                                if s['order'] < station['order']]
            implies = implies_by_station[sid]
            if implies != [x for x in expected_earlier if x in set(implies)]:
                raise ValueError('bad implies order for %s' % sid)
            implied_set = set(implies)
            if sid in implied_set:
                raise ValueError('station implies itself: %s' % sid)
            for other in implies:
                if not implied_set.issuperset(implies_by_station[other]):
                    raise ValueError('implies is not transitive: %s -> %s'
                                     % (sid, other))
            if not implied_set.issubset(set(expected_earlier)):
                raise ValueError('implies points to a later station: %s' % sid)
            for member_id in station['members']:
                if member_id in seen:
                    raise ValueError('quest in two epic stations: %s' % member_id)
                seen.add(member_id)
                fields = epic_quests[member_id]
                if fields['station'] != sid:
                    raise ValueError('station mismatch for %s' % member_id)
                if fields.get('implies', []) != implies:
                    raise ValueError('station implies mismatch for %s' % member_id)
                others = sorted(station['members'] - {member_id})
                if fields.get('variants', []) != others:
                    raise ValueError('bad variants for %s' % member_id)
            for member_id in station['members']:
                if member_id not in station_map[sid]['members']:
                    raise ValueError('station member mismatch for %s' % member_id)
    for quest_id, fields in epic_quests.items():
        if fields['role'] == 'side':
            if ('station' in fields or 'implies' in fields
                    or 'variants' in fields or 'order' in fields):
                raise ValueError('side quest carries station fields: %s' % quest_id)
            if fields['counts_progress']:
                raise ValueError('side quest counts progress: %s' % quest_id)
        elif 'station' not in fields:
            raise ValueError('station quest without station: %s' % quest_id)
