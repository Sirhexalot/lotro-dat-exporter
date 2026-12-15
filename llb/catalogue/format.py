"""The neutral catalogue format shared by the plugin and the website.

The builder writes `catalogue.json` (quests, deeds, area tree) plus one detail
container per language. Both consumers read those files and format their own
artefact; this module only translates between the builder's compact internal
form and the readable JSON, and back for the Lua writer.

Field names in the JSON are readable on purpose (`name`, `level`,
`requires_quests`). The short keys (`n`, `vl`, `v`) exist only to keep the
client's Lua files small, so they stay an implementation detail of the writer.

Design decision of 05.12.2026: test and developer content is not dropped by
the builder. It stays in the JSON with `"hidden": true` and a reason, and the
writers filter exactly like the builder used to. The data is complete, the
decision "do not show" is reversible, and a missing entry has an answer in the
data instead of only in a filter rule.
"""
from __future__ import annotations

import json
from pathlib import Path

from .edges import vocabulary
from .. import __version__

SCHEMA = 3
LOCALES = ('en', 'de', 'fr')
# Reward kinds: compact letter -> readable name.
REWARD_KINDS = {'i': 'item', 'c': 'choice', 't': 'title', 'v': 'virtue',
                'tr': 'trait', 'e': 'emote'}
REWARD_LETTERS = {name: letter for letter, name in REWARD_KINDS.items()}

# Key order of a record in the Lua file. Byte-identical output depends on it,
# because Lua tables keep the insertion order of the Python dict.
ORDER_QUEST = ('id', 'name', 'level', 'path', 'monster_play', 'step_count',
               'scaling', 'giver_position', 'next_quest', 'repeatable',
               'daily_reset', 'time_limit', 'fellowship', 'instance',
               'lotro_points', 'reputation', 'previous_quests', 'giver',
               'requires_quests', 'requires_any', 'min_level',
               'requires_other', 'session_play', 'mutually_exclusive',
               'regions', 'zones', 'areas', 'category_id', 'topic', 'class',
               'origin', 'event', 'world_event_ids', 'epic')
ORDER_DEED = ('id', 'name', 'level', 'path', 'replaced_by', 'monster_play',
              'scaling', 'next_quest', 'repeatable', 'daily_reset',
              'time_limit', 'fellowship', 'instance', 'lotro_points',
              'reputation', 'regions', 'zones', 'areas', 'type', 'class',
              'deed_filter', 'deed_tab', 'deed_group', 'min_level')
DEED_STRUCTURE = ('regions', 'zones', 'areas', 'place_sources', 'type', 'class',
                  'deed_filter', 'deed_tab', 'deed_group', 'min_level')
QUEST_STRUCTURE = ('regions', 'zones', 'areas', 'place_sources', 'category_id',
                   'topic', 'class', 'origin', 'event', 'world_event_ids')

# Compact Lua keys for the explicit structure fields. They are language-neutral
# and deliberately separate from the existing record keys; an empty list is
# omitted so the generated files stay small. `place_sources` stays JSON-only.
STRUCTURE_LUA = {
    'regions': 'rg', 'zones': 'zn', 'areas': 'ar',
    'type': 'ty', 'class': 'cl', 'deed_filter': 'df',
    'deed_tab': 'dt', 'deed_group': 'dg', 'topic': 'tp',
    'origin': 'or', 'event': 'ev', 'category_id': 'ci',
    'world_event_ids': 'wi',
}
# Deed min_level uses its own key; quests keep the existing `vl` key.
DEED_MIN_LEVEL_LUA = 'ml'
# Compact keys inside the nested Lua table `ep` (epic story fields). The JSON
# keeps the readable names; the Lua table exists only for the game client.
EPIC_LUA_KEY = 'ep'
EPIC_LUA = {
    'chain': 'c', 'chain_order': 'co', 'start': 'st',
    'book': 'b', 'book_order': 'bo', 'book_kind': 'bk',
    'role': 'r', 'side_kind': 'sk',
    'station': 's', 'chapter': 'ch', 'order': 'o',
    'counts_progress': 'cp', 'variants': 'v', 'implies': 'i',
}


# ---------------------------------------------------------------- builder side

POINT_NAMES = {'gm': 'map_id', 'map': 'moormap', 'lat': 'latitude', 'lon': 'longitude'}
POINT_KEYS = {readable: short for short, readable in POINT_NAMES.items()}


def point_to_json(point):
    """gt / t / h / hz -> a readable position.

    Key order is preserved, because the Lua file's byte output depends on it and
    hunting hints carry extra fields (`did`, `territory`, `species`, `source`)
    whose order differs from a plain objective."""
    return {POINT_NAMES.get(key, key): value for key, value in point.items()}


def path_to_json(path):
    return [{'key': part['k'], 'label': part['n']} for part in path]


def steps_to_json(steps):
    out = []
    for step in steps:
        goals = []
        for goal in step['g']:
            goal_out = {'text': goal['t'], 'condition': goal.get('k')}
            if 'c' in goal:
                goal_out['count'] = goal['c']
            goals.append(goal_out)
        entry = {'index': step['i'], 'text': list(step['n']), 'goals': goals}
        if step.get('d'):
            # Landmark detections of this objective: [condition position,
            # landmark id]; `conditions`/`required` decide whether the goal
            # needs every condition.
            entry['detections'] = step['d']
            entry['conditions'] = step.get('a')
            entry['required'] = step.get('v')
        out.append(entry)
    return out


def rewards_to_json(entries):
    out = []
    for entry in entries:
        kind = REWARD_KINDS[entry[0]]
        if kind in ('item', 'choice'):
            item = {'kind': kind, 'name': entry[1], 'quality': entry[2],
                    'level': entry[3]}
            if kind == 'item':
                item['count'] = entry[4]
                item['bound'] = entry[5]
                item['item_id'] = entry[6]
            else:
                item['bound'] = entry[4]
                item['item_id'] = entry[5]
            out.append(item)
        else:
            out.append({'kind': kind, 'name': entry[1], 'reward_id': entry[2]})
    return out


def entry_to_json(core, kind, hidden_reason=None):
    """A builder record -> its readable catalogue entry."""
    out = {'id': core['id'],
           'name': core['name'],
           'level': core['l'] if core['l'] != '' else None,
           'path': path_to_json(core['p'])}
    if kind == 'quests':
        out['shareable'] = bool(core.get('shareable'))
        for key in ('raid', 'contains_instance_quest', 'can_bestow_inside_instance',
                    'show_raid_in_journal', 'auto_share', 'pay_to_repeat_cost'):
            if core.get(key) is not None:
                out[key] = core[key]
    structure_keys = DEED_STRUCTURE if kind == 'deeds' else QUEST_STRUCTURE
    for key in structure_keys:
        if key in core:
            out[key] = core[key]
    if kind == 'quests' and 'epic' in core:
        out['epic'] = core['epic']
    if 'replaced_by' in core:
        out['replaced_by'] = core['replaced_by']
    if 'mp' in core:
        out['monster_play'] = True
    if 'sc' in core:
        out['step_count'] = core['sc']
    if 'ls' in core:
        out['scaling'] = True
    if 'gt' in core:
        out['giver_position'] = point_to_json(core['gt'])
    if 'nq' in core:
        out['next_quest'] = core['nq']
    if 'rp' in core:
        out['repeatable'] = core['rp']
    if 'dy' in core:
        out['daily_reset'] = True
    if 'tl' in core:
        out['time_limit'] = core['tl']
    if 'gr' in core:
        out['fellowship'] = core['gr']
    if 'ix' in core:
        out['instance'] = True
    if 'lp' in core:
        out['lotro_points'] = core['lp']
    if 'rf' in core:
        out['reputation'] = {'faction_id': core['rf'][0], 'tier': core['rf'][1]}
    if 'pq' in core:
        out['previous_quests'] = list(core['pq'])
    if 'g' in core:
        out['giver'] = core['g']
    if 'v' in core:
        out['requires_quests'] = list(core['v'])
    if 'vo' in core:
        out['requires_any'] = list(core['vo'])
    if 'vl' in core:
        out['min_level'] = core['vl']
    if 'vb' in core:
        # Compatibility indicator; structured requires edges always imply it.
        out['requires_other'] = True
    if 'rq' in core:
        out['requirements'] = [
            {'target': {'type': row['type'], 'id': row['id']},
             'attributes': row['attributes']}
            for row in core['rq']]
    if 'wg' in core:
        # Candidate hint, not a membership: the English title prefix the entry
        # carries. A warband has no id of its own in the client data.
        out['warband_candidate'] = core['wg']
    if 'x' in core:
        out['session_play'] = True
    if 'ex' in core:
        out['mutually_exclusive'] = list(core['ex'])
    if hidden_reason is not None:
        out['hidden'] = True
        out['hidden_reason'] = hidden_reason
    return out


def detail_to_json(core, detail, kind):
    """The detail part of a record -> its readable container entry."""
    if kind == 'deeds':
        merged = dict(core)
    else:
        merged = dict(detail)
    out = {}
    if 'd' in merged:
        out['description'] = merged['d']
    if 's' in merged:
        out['steps'] = steps_to_json(merged['s'])
    if 't' in merged:
        out['targets'] = [point_to_json(point) for point in merged['t']]
    if 'rw' in merged:
        out['rewards'] = rewards_to_json(merged['rw'])
    if 'h' in merged:
        out['hunting_hints'] = [point_to_json(point) for point in merged['h']]
    if 'hz' in merged:
        out['quest_hints'] = [point_to_json(point) for point in merged['hz']]
    if merged.get('mo'):
        # Creature targets per objective: [objective index, creature id].
        out['monsters'] = [list(row) for row in merged['mo']]
    if merged.get('cq'):
        # Quests this deed wants completed: [objective index, quest id].
        out['completes'] = [list(row) for row in merged['cq']]
    return out


def write_json(path, data):
    """Write deterministically and atomically (temp file + replace)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.new')
    with temp.open('w', encoding='utf-8') as handle:
        json.dump(data, handle, ensure_ascii=False, separators=(',', ':'))
        handle.write('\n')
    temp.replace(path)


def detail_file_name(locale):
    return 'catalogue-details-%s.json' % locale


def epic_to_lua(epic):
    """Readable epic fields -> compact nested table (``ep``)."""
    out = {}
    for key, short in EPIC_LUA.items():
        if key not in epic:
            continue
        value = epic[key]
        if isinstance(value, list):
            if value:
                out[short] = list(value)
        else:
            out[short] = value
    return out


def write_catalogue(directory, records, details, manifest, area_names, area_tree,
                    area_aliases=None, epic_chains=None, epic_stations=None):
    """records: {locale: {'quests': [...], 'deeds': [...]}} of readable entries.
    details: {locale: {id: readable detail}}."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    catalogue = {
        'schema': SCHEMA,
        'generator_version': __version__,
        'kind': 'catalogue',
        'builder_schema': manifest.get('schema', 4),
        'locales': list(LOCALES),
        'sources': manifest.get('sources', {}),
        'source_manifest': manifest.get('source_manifest', {}),
        'counts': {locale: manifest['locales'][locale]['counts'] for locale in LOCALES},
        'english_fallback_texts': {locale: manifest['locales'][locale]['english_fallback_texts']
                                   for locale in LOCALES},
        'area_names': area_names,
        'area_tree': area_tree,
        'area_aliases': dict(area_aliases or {}),
        'epic_chains': list(epic_chains or []),
        'epic_stations': list(epic_stations or []),
        'detail_files': {locale: detail_file_name(locale) for locale in LOCALES},
        'quests': {locale: records[locale]['quests'] for locale in LOCALES},
        'deeds': {locale: records[locale]['deeds'] for locale in LOCALES},
    }
    for locale in LOCALES:
        write_json(directory / detail_file_name(locale), {
            'schema': SCHEMA,
            'generator_version': __version__,
            'locale': locale,
            'entries': details[locale],
        })
    write_json(directory / 'catalogue.json', catalogue)


def write_edges(directory, records, details, giver_ids=None):
    """Project the finished catalogue fields into one edge list per language.

    This is a projection only: no field is changed or duplicated in the other
    direction. The vocabulary is closed and lives in `llb.catalogue.edges`;
    this builder emits the kinds it can evidence from its own scope (quests,
    deeds, areas, rewards, detections); ingredient, result, member_of,
    requires_*, sold_by and bartered_for belong to the other exporters.

    Edges are written for visible entries only, like the Lua and web writers.
    """
    directory = Path(directory)
    npcs = _load_npcs(directory)
    mobs = _load_mobs(directory)
    giver_ids = giver_ids or {}
    for locale in LOCALES:
        rows = []
        # Quests and deeds share one id space, so a prerequisite names no target
        # type of its own: the catalogue records decide it. A target that is in
        # neither set stays out of the edges and is listed in `unresolved`.
        quest_ids = {entry['id'] for entry in records[locale]['quests']}
        deed_ids = {entry['id'] for entry in records[locale]['deeds']}
        unresolved = set()
        for kind in ('quests', 'deeds'):
            node = 'deed' if kind == 'deeds' else 'quest'
            for entry in records[locale][kind]:
                if entry.get('hidden'):
                    continue
                source = {'type': node, 'id': entry['id']}
                npc_id = giver_ids.get(entry['id'])
                if npc_id and npc_id in npcs:
                    rows.append({'from': source,
                                 'to': {'type': 'npc', 'id': npc_id},
                                 'kind': 'bestowed_by', 'attributes': {},
                                 'source': 'Quest_RoleArray/Quest_BestowalRoles'})
                if kind == 'quests' and entry.get('next_quest'):
                    rows.append({'from': source,
                                 'to': {'type': 'quest', 'id': entry['next_quest']},
                                 'kind': 'follows', 'attributes': {},
                                 'source': 'nq'})
                for key, operator in (('requires_quests', 'and'), ('requires_any', 'or')):
                    for target in entry.get(key) or []:
                        target_type = ('deed' if target in deed_ids else
                                       'quest' if target in quest_ids else None)
                        if target_type is None:
                            unresolved.add(target)
                            continue
                        rows.append({'from': source,
                                     'to': {'type': target_type, 'id': target},
                                     'kind': 'prerequisite',
                                     'attributes': {'operator': operator},
                                     'source': 'v' if operator == 'and' else 'vo'})
                for requirement in entry.get('requirements') or []:
                    rows.append({'from': source,
                                 'to': requirement['target'],
                                 'kind': 'requires',
                                 'attributes': requirement.get('attributes') or {},
                                 'source': 'DefaultPermissionBlobStruct'})
                detail = details[locale].get(entry['id']) or {}
                for reward in detail.get('rewards') or []:
                    if reward.get('kind') in ('item', 'choice') and reward.get('item_id'):
                        rows.append({
                            'from': source,
                            'to': {'type': 'item', 'id': reward['item_id']},
                            'kind': 'reward',
                            'attributes': {'quantity': reward.get('count', 1)
                                           if reward['kind'] == 'item' else 1,
                                           'selectable': reward['kind'] == 'choice'},
                            'source': 'rw'})
                    elif reward.get('kind') in ('title', 'virtue', 'trait', 'emote') \
                            and reward.get('reward_id'):
                        rows.append({
                            'from': source,
                            'to': {'type': reward['kind'], 'id': reward['reward_id']},
                            'kind': 'grants',
                            'attributes': {},
                            'source': 'rw'})
                for step in detail.get('steps') or []:
                    for position, landmark in step.get('detections') or []:
                        rows.append({
                            'from': source,
                            'to': {'type': 'landmark', 'id': landmark},
                            'kind': 'detects',
                            'attributes': {'condition': int(position)},
                            'source': 's'})
                for row in detail.get('monsters') or []:
                    # A creature the entry names as a target. Emitted for every
                    # event kind, not only the defeat event; the objective index
                    # is the first one that names it.
                    mob = str(row[1]).upper()
                    if mobs is not None and mob not in mobs:
                        # The entry names a creature the mob table does not
                        # hold: report the gap instead of a dangling edge.
                        unresolved.add(mob)
                        continue
                    rows.append({
                        'from': source,
                        'to': {'type': 'mob', 'id': mob},
                        'kind': 'targets',
                        'attributes': {'objective': row[0]},
                        'source': 'Quest_CompletionConditionArray/QuestEvent_MonsterDID'})
                if kind == 'deeds':
                    for row in detail.get('completes') or []:
                        # Only a deed counts another entry. A quest that names a
                        # completion condition gets no edge of this kind: that
                        # would be a prerequisite, not a deed's progress.
                        target = str(row[1]).upper()
                        target_type = ('deed' if target in deed_ids else
                                       'quest' if target in quest_ids else None)
                        if target_type is None:
                            unresolved.add(target)
                            continue
                        rows.append({
                            'from': source,
                            'to': {'type': target_type, 'id': target},
                            'kind': 'counts',
                            'attributes': {'objective': row[0]},
                            'source': 'Quest_CompletionConditionArray/QuestEvent_QuestComplete'})
                for part in entry['path']:
                    level = part['key'].split(':', 1)[0]
                    if level not in ('region', 'zone', 'area'):
                        continue
                    rows.append({'from': source,
                                 'to': {'type': 'area', 'id': part['key']},
                                 'kind': 'located_in',
                                 'attributes': {'level': level},
                                 'source': 'p'})
        rows = _unique_edges(rows)
        payload = {
            'schema': SCHEMA,
            'generator_version': __version__,
            'kind': 'edges',
            'locale': locale,
            'vocabulary': vocabulary(),
            'edges': rows,
        }
        if unresolved:
            # Targets the catalogue does not hold: a prerequisite or counted
            # quest without a record, or a creature the mob table lacks. Kept
            # visible so a consumer can report the gap instead of a silent drop.
            payload['unresolved'] = sorted(unresolved)
        write_json(directory / ('edges-%s.json' % locale), payload)


def _load_npcs(directory):
    """Return ids represented by the neutral NPC entity file, if available."""
    path = Path(directory) / 'npcs.json'
    if not path.is_file():
        return set()
    data = json.loads(path.read_text(encoding='utf-8'))
    return set(data.get('npcs') or {})


def _load_mobs(directory):
    """Ids of the neutral mob file, or None when that stage did not run.

    `mobs` is a later catalogue stage than this projection, so the file may be
    absent (a `--only catalogue` run). Then every named creature is written and
    nothing is reported: without the table there is nothing to check against.
    """
    path = Path(directory) / 'mobs.json'
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    return set(data.get('mobs') or {})


def write_npcs(directory, source_path):
    """Project quest-giver names into the small localized NPC entity file."""
    source = json.loads(Path(source_path).read_text(encoding='utf-8'))
    npcs = {}
    for ident, record in (source.get('givers') or {}).items():
        names = record.get('name') or {}
        if any(names.get(locale) for locale in LOCALES):
            npcs[ident] = {'name': {locale: names.get(locale) or names.get('en') or ''
                                    for locale in LOCALES}}
    payload = {'schema': SCHEMA, 'generator_version': __version__,
               'kind': 'npcs', 'count': len(npcs), 'npcs': npcs}
    write_json(Path(directory) / 'npcs.json', payload)


def _unique_edges(rows):
    """One edge per (from, to, kind); a repeated reward sums its quantity."""
    seen = {}
    order = []
    for row in rows:
        key = (row['from']['type'], row['from']['id'],
               row['to']['type'], row['to']['id'], row['kind'])
        if key not in seen:
            seen[key] = row
            order.append(key)
        elif row['kind'] == 'reward':
            seen[key]['attributes']['quantity'] = (
                seen[key]['attributes'].get('quantity', 1)
                + row['attributes'].get('quantity', 1))
        elif row['kind'] == 'requires' and row['to']['type'] == 'world_event':
            attributes = seen[key]['attributes']
            attributes['conditions'] = (
                attributes.get('conditions', 1) + row['attributes'].get('conditions', 1))
            operators = {attributes.get('operator'), row['attributes'].get('operator')}
            operators.discard(None)
            if len(operators) > 1:
                attributes['operator'] = sorted(operators)
    return [seen[key] for key in order]


# ------------------------------------------------------------------ reader side

def load(directory):
    """Read catalogue.json and its detail files. -> (catalogue, details)."""
    directory = Path(directory)
    catalogue = json.loads((directory / 'catalogue.json').read_text(encoding='utf-8'))
    if catalogue.get('schema') != SCHEMA:
        raise ValueError('unsupported catalogue schema: %r' % catalogue.get('schema'))
    details = {}
    for locale, name in (catalogue.get('detail_files') or {}).items():
        details[locale] = json.loads((directory / name).read_text(encoding='utf-8'))['entries']
    return catalogue, details


def entries(catalogue, locale, kind):
    """Visible entries only. The writers filter the same way the builder used to."""
    for entry in catalogue[kind][locale]:
        if not entry.get('hidden'):
            yield entry


def point_to_lua(point):
    return {POINT_KEYS.get(key, key): value for key, value in point.items()}


def path_to_lua(path):
    return [{'k': part['key'], 'n': part['label']} for part in path]


def steps_to_lua(steps):
    out = []
    for step in steps:
        goals = []
        for goal in step['goals']:
            goal_out = {'t': goal['text'], 'k': goal['condition']}
            if 'count' in goal:
                goal_out['c'] = goal['count']
            goals.append(goal_out)
        out.append({'i': step['index'], 'n': list(step['text']), 'g': goals})
    return out


def rewards_to_lua(entries):
    out = []
    for entry in entries:
        kind = REWARD_LETTERS[entry['kind']]
        if entry['kind'] in ('item', 'choice'):
            row = [kind, entry['name'], entry['quality'], entry['level']]
            if entry['kind'] == 'item':
                row.append(entry['count'])
            row.append(entry['bound'])
            row.append(entry['item_id'])
            out.append(row)
        else:
            out.append([kind, entry['name']])
    return out


def entry_to_lua(entry, kind):
    """A readable catalogue entry -> the compact record the Lua file holds."""
    record = {'id': entry['id'], 'name': entry['name'],
              'l': entry['level'] if entry['level'] is not None else '',
              'p': path_to_lua(entry['path'])}
    order = ORDER_DEED if kind == 'deeds' else ORDER_QUEST
    for key in order[4:]:
        if key == 'replaced_by' and 'replaced_by' in entry:
            record['replaced_by'] = entry['replaced_by']
        elif key == 'monster_play' and entry.get('monster_play'):
            record['mp'] = 1
        elif key == 'step_count' and 'step_count' in entry:
            record['sc'] = entry['step_count']
        elif key == 'scaling' and entry.get('scaling'):
            record['ls'] = 1
        elif key == 'giver_position' and 'giver_position' in entry:
            record['gt'] = point_to_lua(entry['giver_position'])
        elif key == 'next_quest' and 'next_quest' in entry:
            record['nq'] = entry['next_quest']
        elif key == 'repeatable' and 'repeatable' in entry:
            record['rp'] = entry['repeatable']
        elif key == 'daily_reset' and entry.get('daily_reset'):
            record['dy'] = 1
        elif key == 'time_limit' and 'time_limit' in entry:
            record['tl'] = entry['time_limit']
        elif key == 'fellowship' and 'fellowship' in entry:
            record['gr'] = entry['fellowship']
        elif key == 'instance' and entry.get('instance'):
            record['ix'] = 1
        elif key == 'lotro_points' and 'lotro_points' in entry:
            record['lp'] = entry['lotro_points']
        elif key == 'reputation' and 'reputation' in entry:
            record['rf'] = [entry['reputation']['faction_id'],
                            entry['reputation']['tier']]
        elif key == 'previous_quests' and 'previous_quests' in entry:
            record['pq'] = list(entry['previous_quests'])
        elif key == 'giver' and 'giver' in entry:
            record['g'] = entry['giver']
        elif key == 'requires_quests' and 'requires_quests' in entry:
            record['v'] = list(entry['requires_quests'])
        elif key == 'requires_any' and 'requires_any' in entry:
            record['vo'] = list(entry['requires_any'])
        elif key == 'min_level' and 'min_level' in entry:
            if kind == 'deeds':
                record[DEED_MIN_LEVEL_LUA] = entry['min_level']
            else:
                record['vl'] = entry['min_level']
        elif key == 'requires_other' and entry.get('requires_other'):
            record['vb'] = 1
        elif key == 'session_play' and entry.get('session_play'):
            record['x'] = 1
        elif key == 'mutually_exclusive' and 'mutually_exclusive' in entry:
            record['ex'] = list(entry['mutually_exclusive'])
        elif key in STRUCTURE_LUA and key in entry:
            value = entry[key]
            if isinstance(value, list):
                if value:
                    record[STRUCTURE_LUA[key]] = list(value)
            elif value is not None:
                record[STRUCTURE_LUA[key]] = value
        elif key == 'epic' and isinstance(entry.get('epic'), dict):
            record[EPIC_LUA_KEY] = epic_to_lua(entry['epic'])
    return record


TARGET_POINT_KEYS = ('map_id', 'moormap', 'latitude', 'longitude', 'step')


def target_to_lua(point):
    """Target points keep the Lua shape they always had; the added
    objective/condition/location fields live in the JSON detail only."""
    return point_to_lua({key: value for key, value in point.items()
                         if key in TARGET_POINT_KEYS})


def detail_to_lua(detail):
    out = {'d': detail.get('description', ''), 's': steps_to_lua(detail.get('steps') or []),
           't': [target_to_lua(point) for point in detail.get('targets') or []]}
    if 'rewards' in detail:
        out['rw'] = rewards_to_lua(detail['rewards'])
    return out


def deed_detail_to_record(record, detail):
    """Deeds carry their detail in the same file: id, name, l, p, replaced_by,
    mp, d, s, t, rw, h, hz, followed by the remaining record keys (lotro
    points, reputation, structure fields, min_level) in record order."""
    merged = {'id': record['id'], 'name': record['name'],
              'l': record['l'], 'p': record['p']}
    if 'replaced_by' in record:
        merged['replaced_by'] = record['replaced_by']
    if 'mp' in record:
        merged['mp'] = record['mp']
    merged['d'] = detail.get('description', '')
    merged['s'] = steps_to_lua(detail.get('steps') or [])
    merged['t'] = [target_to_lua(point) for point in detail.get('targets') or []]
    if 'rewards' in detail:
        merged['rw'] = rewards_to_lua(detail['rewards'])
    if 'hunting_hints' in detail:
        merged['h'] = [point_to_lua(point) for point in detail['hunting_hints']]
    if 'quest_hints' in detail:
        merged['hz'] = [point_to_lua(point) for point in detail['quest_hints']]
    for key, value in record.items():
        if key not in merged:
            merged[key] = value
    return merged
