"""Stage 2 for warbands: the landscape warbands as one family.

The client has no warband object. No class, no property and no map-note type
names one: the master property registry holds only the epic-battle prototypes
(`BigBattles_Prototype_Warband_*`) and one Wildermore quest variable, and not a
single map note in `client_general.dat` carries the `Warband` bit of
`MapNoteType` (26). The client does state, for every warband, one quest named
after it — "Warband: <name>", "Kampfgruppe: <name>", "Troupe de guerre :
<name>" — and that quest names the leader creature in its kill objective
(`QuestEvent_MonsterDID`). The warband deeds count those quests with
`QuestEvent_QuestComplete`, so the quest is the anchor, the creature is the
identity, and this stage writes one row per leader creature.

A row is keyed by the leader's client record id and carries what client records
state, nothing else:

* `name` — the leader creature's name in DE/EN/FR (`mobs.json`)
* `title` — the warband quest's title in DE/EN/FR, the client's own name for
  the encounter ("Warband: Dahámab")
* `description` — the quest description, where the client has one
* `level` — `Quest_ChallengeLevel`
* `path` — the quest's region/zone/category keys from `catalogue.json`
* `area` — the deepest resolved landscape (area, else zone, else region)
* `places` — every recorded position of the leader (`mobs.json` places)
* `quests` — the warband's quest ids; Wildermore's "Warband II" shares a leader
  with the base quest, so a warband can name two
* `deeds` — the deeds whose objectives complete one of those quests
* `group` — `raid`, `fellowship`, `small_fellowship` as the quest marks them
* `repeatable`, `daily_reset`, `retry_seconds` — the reset state the warband's
  quests state (the shortest retry wins)
* `min_level`, `mutually_exclusive` — from the built quest rows (the lowest
  gate, the union of the exclusions)
* `reputation` — `Quest_PositiveFaction` with the faction's name
* `loot` — the quest treasure table (`Quest_QuestTreasureDID`) resolved through
  `rewards.json`, each row naming the item from `items.json`

A field the client does not carry is absent, never 0 or "unknown". Warbands
have no stated time window, no member count and no spawn condition beyond the
quest's reset, so those keys do not exist.

    python3 -m llb.catalogue.warbands \\
        --export ../lotro-data/full-dat-en-de-fr-2026-12-09 \\
        --catalogue ~/.cache/llb-catalogue/catalogue.json \\
        --mobs ~/.cache/llb-catalogue/mobs.json \\
        --rewards ../lotro-data/rewards-2026-12-09/rewards.json \\
        --items ~/.cache/llb-catalogue/items.json \\
        --factions ~/.cache/llb-catalogue/factions.json \\
        --output ~/.cache/llb-catalogue/warbands.json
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
# The client's own name for the family, in each language. The English prefix is
# the one the built quest rows already mark as `warband_candidate`.
PREFIX = re.compile(r'^\s*Warband( II)?\s*:', re.I)
PREFIXES = {
    'en': re.compile(r'^\s*Warband( II)?\s*:', re.I),
    'de': re.compile(r'^\s*Kampfgruppe( II)?\s*:', re.I),
    'fr': re.compile(r'^\s*Troupe de guerre( II)?\s*:', re.I),
}


def localized(value) -> dict:
    """A raw ``{language: text}`` block, cleaned; a missing language stays out."""
    if not isinstance(value, dict):
        return {}
    result = {}
    for language in LANGUAGES:
        text = value.get(language)
        if isinstance(text, str) and text.strip():
            result[language] = clean_name(text, language) or text.strip()
    return result


def identifier(raw) -> str | None:
    try:
        return '%08X' % (int(raw) & 0xffffffff)
    except (TypeError, ValueError):
        return None


def record_id(value) -> str | None:
    """A client id that may arrive as an int DID or as an eight-digit hex string."""
    if isinstance(value, int):
        return identifier(value)
    try:
        return '%08X' % int(str(value), 16)
    except (TypeError, ValueError):
        return None


def leader(raw) -> int | None:
    """The creature the quest's kill objective names, as a DID."""
    for objective in raw.get('objectives') or []:
        for condition in objective.get('Quest_CompletionConditionArray') or []:
            for event in condition:
                if isinstance(event, dict) and event.get('QuestEvent_MonsterDID'):
                    return int(event['QuestEvent_MonsterDID'])
    return None


def warband_quest(raw) -> bool:
    """A warband quest carries the family's name in all three languages."""
    texts = (raw.get('title') or {}).get('texts') or {}
    return all(pattern.match(texts.get(language) or '')
               for language, pattern in PREFIXES.items())


def index_quests(path) -> dict:
    rows = {}
    if path and Path(path).is_file():
        for row in json.loads(Path(path).read_text(encoding='utf-8')):
            rows[row['id']] = row
    return rows


def index_deeds(export) -> dict:
    """Quest DID -> deed ids, from the deeds that complete a quest."""
    path = Path(export) / 'deeds.json'
    found = {}
    if not path.is_file():
        return found
    for deed in json.loads(path.read_text(encoding='utf-8')):
        for objective in deed.get('objectives') or []:
            for condition in objective.get('Quest_CompletionConditionArray') or []:
                for event in condition:
                    if not isinstance(event, dict):
                        continue
                    quest = event.get('QuestEvent_QuestComplete')
                    if quest:
                        found.setdefault(int(quest), set()).add(deed['id'])
    return {ident: sorted(ids) for ident, ids in found.items()}


def area_index(path) -> dict:
    """The area tree's keys and labels, readable by key."""
    if not path or not Path(path).is_file():
        return {}
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    return {entry['key']: entry.get('labels') or {} for entry in data.get('area_tree') or []}


def group(properties: dict) -> dict:
    """The group size the quest recommends, as the client's own flags."""
    result = {}
    if properties.get('Quest_IsRaidQuest') == 1:
        result['raid'] = True
    if properties.get('Quest_IsFellowshipRecommended') == 1:
        result['fellowship'] = True
    if properties.get('Quest_IsSmallFellowshipRecommended') == 1:
        result['small_fellowship'] = True
    return result


def loot(properties: dict, rewards: dict, items: dict) -> dict:
    """The quest's treasure table, each row resolved against the item list."""
    treasure = identifier(properties.get('Quest_QuestTreasureDID'))
    if not treasure:
        return {}
    table = (rewards.get('tables') or {}).get(treasure) or {}
    rows = []
    for ident, count in table.get('fixed') or []:
        row = {'item': ident, 'count': count, 'choice': False}
        name = localized((items.get(ident) or {}).get('name'))
        if name:
            row['name'] = name
        rows.append(row)
    for ident, _ in table.get('choice') or []:
        row = {'item': ident, 'choice': True}
        name = localized((items.get(ident) or {}).get('name'))
        if name:
            row['name'] = name
        rows.append(row)
    result = {'treasure': treasure}
    if rows:
        result['rows'] = rows
    return result


def reputation(properties: dict, factions: dict) -> dict:
    entry = properties.get('Quest_PositiveFaction') or {}
    ident = identifier(entry.get('Quest_FactionDID'))
    if not ident:
        return {}
    result = {'id': ident}
    tier = entry.get('Quest_RepTier')
    if isinstance(tier, int):
        result['tier'] = tier
    name = localized((factions.get(ident) or {}).get('name'))
    if name:
        result['name'] = name
    return result


def build(export, catalogue, mobs, output, rewards_path=None, items_path=None,
          factions_path=None) -> dict:
    export = Path(export)
    quests = index_quests(export / 'quests.json')
    deed_links = index_deeds(export)
    areas = area_index(catalogue)
    cat_quests = {}
    if catalogue and Path(catalogue).is_file():
        data = json.loads(Path(catalogue).read_text(encoding='utf-8'))
        cat_quests = {language: {row['id']: row
                                for row in (data.get('quests') or {}).get(language) or []}
                      for language in LANGUAGES}
    mob_rows = {}
    if mobs and Path(mobs).is_file():
        mob_rows = json.loads(Path(mobs).read_text(encoding='utf-8')).get('mobs') or {}
    rewards = {}
    if rewards_path and Path(rewards_path).is_file():
        rewards = json.loads(Path(rewards_path).read_text(encoding='utf-8'))
    items = {}
    if items_path and Path(items_path).is_file():
        items = json.loads(Path(items_path).read_text(encoding='utf-8')).get('items') or {}
    factions = {}
    if factions_path and Path(factions_path).is_file():
        entries = (json.loads(Path(factions_path).read_text(encoding='utf-8'))
                   .get('factions') or {})
        if isinstance(entries, dict):
            # catalogue.json-stage keying: record id -> entry
            factions = {ident: entry for ident, entry in entries.items()}
        else:
            factions = {record_id(entry.get('id')): entry for entry in entries
                        if record_id(entry.get('id'))}

    # One warband per leader creature: every warband quest of a leader lands in
    # the same row, so Wildermore's "Warband II" does not count twice.
    leaders = {}
    skipped = 0
    for ident, raw in quests.items():
        if not warband_quest(raw):
            continue
        did = leader(raw)
        if not did:
            skipped += 1
            continue
        leaders.setdefault(did, []).append(ident)

    rows = {}
    for did, quest_ids in sorted(leaders.items()):
        # The base quest (without the "II") names the warband.
        def numbered(ident):
            english = ((quests[ident].get('title') or {}).get('texts') or {}).get('en') or ''
            return 1 if re.search(r'\bII\s*:', english) else 0

        quest_ids = sorted(quest_ids, key=lambda ident: (numbered(ident), ident))
        primary = quest_ids[0]
        raw = quests[primary]
        properties = raw.get('properties') or {}
        record = '%08X' % did
        # mobs.json keys the creature by its record id, which the leader DID
        # names; a leader the export did not place stays without `places`.
        row = {'id': record, 'creature': did,
               'name': localized((mob_rows.get(record) or {}).get('name')),
               'title': localized((raw.get('title') or {}).get('texts'))}
        description = localized((raw.get('description') or {}).get('texts'))
        if description:
            row['description'] = description
        level = properties.get('Quest_ChallengeLevel')
        if isinstance(level, int):
            row['level'] = level
        cat = (cat_quests.get('de') or {}).get(primary) or \
              (cat_quests.get('en') or {}).get(primary) or {}
        path = [part['key'] for part in cat.get('path') or []]
        if path:
            row['path'] = path
            for prefix in ('area:', 'zone:', 'region:'):
                key = next((part for part in path
                            if part.startswith(prefix) and part in areas), None)
                if key:
                    row['area'] = {'key': key, 'labels': areas[key]}
                    break
        places = (mob_rows.get(record) or {}).get('places')
        if places:
            row['places'] = places
        row['quests'] = quest_ids
        deeds = sorted({deed for ident in quest_ids
                        for deed in deed_links.get(int(ident, 16), [])})
        if deeds:
            row['deeds'] = deeds
        marks = {}
        minimum = []
        exclusions = []
        for ident in quest_ids:
            stated = (quests[ident].get('properties') or {})
            marks.update(group(stated))
            if stated.get('Quest_IsDailyGlobalReset') == 1:
                row['daily_reset'] = True
            retry = stated.get('Quest_SecondsUntilRetry')
            if isinstance(retry, int) and retry > 0:
                row['retry_seconds'] = min(row.get('retry_seconds', retry), retry)
            if stated.get('Quest_MaxTimesCompletable') == -1:
                row['repeatable'] = True
            built = ((cat_quests.get('de') or {}).get(ident)
                     or (cat_quests.get('en') or {}).get(ident) or {})
            if isinstance(built.get('min_level'), int):
                minimum.append(built['min_level'])
            exclusions.extend(built.get('mutually_exclusive') or [])
        if marks:
            row['group'] = marks
        if minimum:
            row['min_level'] = min(minimum)
        if exclusions:
            row['mutually_exclusive'] = sorted(set(exclusions))
        standing = reputation(properties, factions)
        if standing:
            row['reputation'] = standing
        drops = loot(properties, rewards, items)
        if drops:
            row['loot'] = drops
        rows[record] = row

    def count(predicate) -> int:
        return sum(1 for row in rows.values() if predicate(row))

    def without(language) -> int:
        return count(lambda row: language not in (row['name'] or {}))

    result = {
        'schema': SCHEMA,
        'generator_version': __version__,
        'kind': 'warbands',
        'count': len(rows),
        'sources': sources(export / 'quests.json', export / 'deeds.json', catalogue,
                           mobs, rewards_path, items_path, factions_path),
        'counts': {
            'warbands': len(rows),
            'quests': sum(len(row['quests']) for row in rows.values()),
            'skipped_without_leader': skipped,
            'with_title': count(lambda row: bool(row.get('title'))),
            'with_description': count(lambda row: 'description' in row),
            'with_level': count(lambda row: 'level' in row),
            'with_path': count(lambda row: 'path' in row),
            'with_area': count(lambda row: 'area' in row),
            'with_places': count(lambda row: 'places' in row),
            'places': sum(len(row.get('places') or []) for row in rows.values()),
            'with_deeds': count(lambda row: 'deeds' in row),
            'with_group': count(lambda row: 'group' in row),
            'repeatable': count(lambda row: row.get('repeatable')),
            'daily_reset': count(lambda row: row.get('daily_reset')),
            'with_retry_seconds': count(lambda row: 'retry_seconds' in row),
            'with_reputation': count(lambda row: 'reputation' in row),
            'with_loot': count(lambda row: 'loot' in row),
            'loot_rows': sum(len((row.get('loot') or {}).get('rows') or [])
                             for row in rows.values()),
            'also_in_mobs': sum(1 for row in rows.values()
                                if row['id'] in mob_rows),
            'without_name_de': without('de'),
            'without_name_en': without('en'),
            'without_name_fr': without('fr'),
        },
        'warbands': rows,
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
    cache = Path.home() / '.cache/llb-catalogue'
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--export', type=Path, required=True,
                        help='the dated client export directory (quests.json, deeds.json)')
    parser.add_argument('--catalogue', type=Path, default=cache / 'catalogue.json',
                        help='catalogue.json of this build, for paths and areas')
    parser.add_argument('--mobs', type=Path, default=cache / 'mobs.json',
                        help='mobs.json of this build, for the leader and its places')
    parser.add_argument('--rewards', type=Path, default=None,
                        help='rewards.json of the same export, for the treasure tables')
    parser.add_argument('--items', type=Path, default=cache / 'items.json')
    parser.add_argument('--factions', type=Path, default=cache / 'factions.json')
    parser.add_argument('--output', type=Path, default=cache / 'warbands.json')
    args = parser.parse_args()
    result = build(args.export, args.catalogue, args.mobs, args.output, args.rewards,
                   args.items, args.factions)
    counts = result['counts']
    print('warbands: %(warbands)d (%(with_area)d with an area, %(with_places)d placed, '
          '%(with_deeds)d with a deed) -> %(path)s'
          % {**counts, 'path': args.output})
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
