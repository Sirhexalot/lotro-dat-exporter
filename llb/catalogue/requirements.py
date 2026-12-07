"""Translate evidenced permission-blob conditions into typed catalog edges."""
from __future__ import annotations

from collections import defaultdict


def _hex_id(value):
    try:
        return '%08X' % (int(value) & 0xffffffff)
    except (TypeError, ValueError):
        return None


def extract(blob, race_ids_by_code=None):
    """Return supported requirements as target type/id/attributes rows.

    Unsupported conditions are intentionally omitted; callers retain the
    legacy compatibility flag when any non-quest condition is present.
    """
    rows = []

    def add(target_type, target, requirement_kind=None, **attributes):
        if target is not None and target != '':
            attrs = ({'kind': requirement_kind} if requirement_kind else {})
            attrs.update(attributes)
            rows.append({'type': target_type, 'id': str(target), 'attributes': attrs})

    for race in blob.get('Usage_RequiredRaces') or []:
        try:
            target = (race_ids_by_code or {}).get(int(race))
        except (TypeError, ValueError):
            target = None
        add('race', target, 'race')
    faction = blob.get('Usage_RequiredFaction')
    if isinstance(faction, dict) and faction.get('Usage_RequiredFaction_DataID') is not None:
        attrs = {}
        if faction.get('Usage_RequiredFaction_Tier') is not None:
            attrs['tier'] = faction['Usage_RequiredFaction_Tier']
        add('faction', _hex_id(faction['Usage_RequiredFaction_DataID']), 'faction', **attrs)
    profession = blob.get('Usage_RequiredCraftProfession')
    if profession is not None:
        attrs = {}
        if blob.get('Usage_RequiredCraftProficiency') is not None:
            attrs['proficiency'] = blob['Usage_RequiredCraftProficiency']
        add('profession', _hex_id(profession), 'profession', **attrs)
    for field, operator in (('Usage_RequiredTrait', 'and'),
                            ('Usage_RequiredTrait_OrList', 'or')):
        value = blob.get(field)
        values = value if isinstance(value, list) else ([value] if value is not None else [])
        for trait in values:
            add('trait', _hex_id(trait), 'trait', operator=operator)
    if blob.get('Usage_RequiredEffect') is not None:
        add('effect', _hex_id(blob['Usage_RequiredEffect']), 'effect')
    if blob.get('Usage_MinGloryRank') is not None:
        add('rank', blob['Usage_MinGloryRank'], 'glory_rank')
    maximum = blob.get('Usage_MaxLevel')
    if isinstance(maximum, int):
        add('level', maximum, 'level_cap')
    for field, operator in (('Usage_WorldEvent_AllConditionList', 'and'),
                            ('Usage_WorldEvent_AnyConditionList', 'or')):
        grouped = defaultdict(int)
        for condition in blob.get(field) or []:
            target = (_hex_id(condition.get('WorldEvent_WorldEvent'))
                      if isinstance(condition, dict) else None)
            if target:
                grouped[target] += 1
        for target, count in grouped.items():
            add('world_event', target, 'world_event', operator=operator, conditions=count)
    return rows
