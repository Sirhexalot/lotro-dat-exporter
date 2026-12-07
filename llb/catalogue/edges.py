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
    Entity('item', 'Item', 'eight-digit hex id',
           'An item of the client item table.'),
    Entity('recipe', 'Recipe', 'eight-digit hex id',
           'A crafting recipe of the client recipe table.'),
    Entity('area', 'Area', 'key of the area tree, e.g. `zone:The Shire`',
           'Region, landscape or sub-area; the tree names the parents.'),
    Entity('class', 'Class', 'client class key, e.g. `HUNTER`',
           'A playable class; the trait tree and the item binding use it.'),
    Entity('level', 'Level', 'decimal number as text',
           'A character level. Not an object of its own; it groups what a '
           'level requires.'),
    Entity('set', 'Item set', 'set id from the item export',
           'An armour or jewellery set the items name as their set.'),
    Entity('vendor', 'Vendor', 'eight-digit hex id',
           'A vendor or barterer; the NPC and barter records share the id.'),
    Entity('title', 'Title', 'eight-digit hex id',
           'A character title granted by a quest or deed.'),
    Entity('virtue', 'Virtue', 'eight-digit hex id',
           'A virtue granted by a quest or deed.'),
    Entity('trait', 'Trait', 'eight-digit hex id',
           'A class or racial trait granted by a quest or deed.'),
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
    EdgeKind('reward', ('quest', 'deed'), ('item',), ('quantity', 'selectable'),
             'edges-<language>.json',
             'reward table entries of kind `item` (`i`) and `choice` (`c`)'),
    EdgeKind('grants', ('quest', 'deed'), ('title', 'virtue', 'trait', 'emote'),
             (), 'edges-<language>.json',
             'reward table entries of kind `t`, `v`, `tr` and `e`'),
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
    EdgeKind('dropped_in', ('item',), ('container',), ('chance',),
             None,
             'the chest export',
             'waits for the chest data to move into the catalogue'),
    EdgeKind('detects', ('quest', 'deed'), ('landmark',), ('condition',),
             'edges-<language>.json',
             'quest objective landmark events (`QuestEvent_LandmarkDID`)'),
    EdgeKind('located_in', ('quest', 'deed'), ('area',), ('level',),
             'edges-<language>.json',
             'the thematic path of the entry (`p`)'),
    EdgeKind('part_of', ('instance',), ('cluster',), (),
             None,
             'the instance finder export',
             'waits for the instance finder to move into the catalogue'),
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
