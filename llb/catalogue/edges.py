"""The catalogue's closed edge vocabulary and entity directory.

The writers take both from here, so a new edge kind or entity is added once.
One direction only: every edge names the export field it is read from, and a
consumer derives the inverse. An edge kind that no exporter evidences yet has
no artifact (`None`) and appears in the ERD's "not emitted" list, never in the
diagram itself.

    from llb.catalogue.edges import vocabulary
    print(vocabulary())          # ordered kind names
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Entity:
    key: str
    label: str
    identifier: str
    note: str = ''


# Entity types an edge can point at. The identifier shape is what the JSON
# stores; it is not a validation rule for the smaller numbers the client uses
# for level and cluster.
ENTITIES = (
    Entity('quest', 'Quest', 'eight-digit hex id',
           'A quest or epic book chapter of the client quest table.'),
    Entity('deed', 'Deed', 'eight-digit hex id',
           'A deed, including the class and race deeds.'),
    Entity('npc', 'NPC', 'eight-digit hex id',
           'An NPC of the client NPC table with its services and placements; '
           'a quest bestower that is not an NPC shares the id.'),
    Entity('mob', 'Mob', 'eight-digit hex id',
           'A creature template of the client mob class; a quest or deed names '
           'it as a target. The name lives in `mobs.json`.'),
    Entity('item', 'Item', 'eight-digit hex id',
           'An item of the client item table.'),
    Entity('recipe', 'Recipe', 'eight-digit hex id',
           'A crafting recipe of the client recipe table.'),
    Entity('area', 'Area', 'key of the area tree, e.g. `zone:The Shire`',
           'Region, landscape or sub-area; the tree names the parents.'),
    Entity('class', 'Class', 'client class key, e.g. `Hunter`',
           'A playable class or a monster-player class; the trait tree and the '
           'item binding use it.'),
    Entity('level', 'Level', 'decimal number as text',
           'A character level. Not an object of its own; it groups what a '
           'level requires.'),
    Entity('set', 'Item set', 'set id from the item export',
           'An armour or jewellery set the items name as their set.'),
    Entity('vendor', 'Vendor', 'eight-digit hex id',
           'A vendor or barterer; the NPC and barter records share the id.'),
    Entity('title', 'Title', 'eight-digit hex id',
           'A character title granted by a quest or deed.'),
    Entity('virtue', 'Virtue', 'decimal client id',
           'A virtue granted by a quest or deed.'),
    Entity('trait', 'Trait', 'eight-digit hex id',
           'A class or racial trait granted by a quest or deed.'),
    Entity('race', 'Race', 'client race id',
           'A playable race.'),
    Entity('faction', 'Faction', 'eight-digit hex id',
           'A reputation faction.'),
    Entity('profession', 'Profession', 'client profession id',
           'A crafting profession.'),
    Entity('effect', 'Effect', 'eight-digit hex id',
           'A client effect.'),
    Entity('rank', 'Glory rank', 'decimal number as text',
           'A minimum glory rank.'),
    Entity('world_event', 'World event', 'eight-digit hex id',
           'An external world-event condition identifier; no name file is available.'),
    Entity('emote', 'Emote', 'eight-digit hex id',
           'An emote granted by a quest or deed.'),
    Entity('landmark', 'Landmark', 'eight-digit hex id',
           'A landmark the client names as a detection target.'),
    Entity('container', 'Container', 'eight-digit hex id',
           'A loot chest or other container an item drops from.'),
    Entity('instance', 'Instance', 'eight-digit hex id',
           'A private encounter template; the instance browser starts from it.'),
    Entity('cluster', 'Cluster', 'numeric finder category',
           'The finder category an instance belongs to (Defensive, Raid, …).'),
)
ENTITY_BY_KEY = {entity.key: entity for entity in ENTITIES}


@dataclass(frozen=True)
class EdgeKind:
    name: str
    source: tuple
    target: tuple
    fields: tuple
    artifact: str | None
    evidence: str
    note: str = ''


# Order is the order of the `vocabulary` list in every edge file. Keep it
# stable: reward edges are sums, so a reordering would rewrite the files.
EDGE_KINDS = (
    EdgeKind('prerequisite', ('quest', 'deed'), ('quest', 'deed'), ('operator',),
             'edges-<language>.json',
             '`requires_quests` (`v`) and `requires_any` (`vo`); the target type '
             'comes from the catalogue ids'),
    EdgeKind('requires', ('quest', 'deed'),
             ('race', 'faction', 'profession', 'trait', 'effect', 'rank', 'level',
              'world_event'),
             ('kind', 'operator', 'tier', 'proficiency', 'conditions'),
             'edges-<language>.json',
             '`DefaultPermissionBlobStruct` requirement fields on quests and deeds',
             'Other source conditions without a supported target remain reflected by requires_other.'),
    EdgeKind('reward', ('quest', 'deed'), ('item',), ('quantity', 'selectable'),
             'edges-<language>.json',
             'reward table entries of kind `item` (`i`) and `choice` (`c`)'),
    EdgeKind('grants', ('quest', 'deed'), ('title', 'virtue', 'trait', 'emote'),
             (), 'edges-<language>.json',
             'reward table entries of kind `t`, `v`, `tr` and `e`'),
    EdgeKind('bestowed_by', ('quest', 'deed'), ('npc',), (),
             'edges-<language>.json',
             '`Quest_RoleArray` bestowal role (fallback `Quest_BestowalRoles`)',
             'Only the first/primary named bestower is emitted, matching `giver`; '
             'a missing NPC id or name produces no edge.'),
    EdgeKind('follows', ('quest',), ('quest',), (),
             'edges-<language>.json', '`Quest_NextQuest` (`nq`)'),
    EdgeKind('ingredient', ('recipe',), ('item',), ('quantity', 'optional', 'chance'),
             'recipe-edges.json',
             'recipe ingredients and optional ingredients'),
    EdgeKind('result', ('recipe',), ('item',), ('quantity', 'critical'),
             'recipe-edges.json',
             'recipe result and critical result'),
    EdgeKind('member_of', ('item',), ('set',), (),
             'item-edges.json',
             'the item export\'s set membership (`set_id`)'),
    EdgeKind('sold_by', ('item',), ('vendor',), (),
             'vendor-edges.json',
             'the vendor export\'s stock list'),
    EdgeKind('bartered_for', ('item',), ('vendor',), (),
             'vendor-edges.json',
             'the barter profiles\' received items'),
    EdgeKind('dropped_in', ('item',), ('container',), (),
             'container-edges.json',
             "the container's loot tables, resolved with the client rules"),
    EdgeKind('detects', ('quest', 'deed'), ('landmark',), ('condition',),
             'edges-<language>.json',
             'quest objective landmark events (`QuestEvent_LandmarkDID`)'),
    EdgeKind('located_in', ('quest', 'deed'), ('area',), ('level',),
             'edges-<language>.json',
             'the thematic path of the entry (`p`)'),
    EdgeKind('part_of', ('instance',), ('cluster',), (),
             'instance-edges.json',
             "the finder's encounter category"),
    EdgeKind('same_as', ('item',), ('item',), (),
             'item-edges.json',
             'identical name in DE/EN/FR plus category and slot',
             'Every member of a group points at the group\'s lowest id; the '
             'groups are derived transitively, not as pairs.'),
    EdgeKind('requires_class', ('item',), ('class',), (),
             'item-edges.json',
             'the item export\'s class binding (`rc`)'),
    EdgeKind('requires_level', ('item',), ('level',), (),
             'item-edges.json',
             'the item export\'s minimum level (`ml`)'),
    EdgeKind('targets', ('quest', 'deed'), ('mob',), ('objective',),
             'edges-<language>.json',
             'quest/deed objective events (`QuestEvent_MonsterDID`); every event '
             'kind that names a creature counts, not only the defeat event',
             'One edge per (entry, creature); the objective index comes from the '
             'first objective that names it.'),
    EdgeKind('counts', ('deed',), ('quest', 'deed'), ('objective',),
             'edges-<language>.json',
             'deed objective events (`QuestEvent_QuestComplete`)',
             'The deed is advanced by completing the named quest or deed; it does '
             'not gate it. The target type comes from the catalogue ids, because '
             'quests and deeds share one id space.'),
)
EDGE_KIND_BY_NAME = {kind.name: kind for kind in EDGE_KINDS}


def vocabulary():
    """The closed vocabulary in its stable order, as the edge files store it."""
    return [kind.name for kind in EDGE_KINDS]


def emitted():
    """Only the kinds an exporter writes today."""
    return [kind for kind in EDGE_KINDS if kind.artifact]


def for_artifact(artifact):
    """The kinds a named edge file carries."""
    return [kind for kind in emitted() if kind.artifact == artifact]
