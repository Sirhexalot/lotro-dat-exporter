"""Read a landblock info record (class 0x80200000 + block coordinates).

The layout follows Companion's `LandblockInfoLoader`: cross links, header
indices, cells (a cell may name its own dungeon), static entities, entity links,
block properties and weenies. Every section has its own length, so the whole
record must be read in order; skipping a section with the wrong size shifts
everything behind it.

Ported from LOTRO Companion (Apache 2.0, Damien Morcellet); see `NOTICE`.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .properties import PropertiesSet, Reader, read_position


@dataclass
class Entity:
    iid: int = 0
    type: int = 0
    did: int = 0
    physics: int = 0
    position: tuple[float, float, float] | None = None
    properties: PropertiesSet | None = None
    name: str | None = None


@dataclass
class Link:
    name: str
    iid: int
    to_iid: int
    from_iid: int
    type: int
    properties: PropertiesSet | None = None


@dataclass
class Weenie:
    iid: int
    properties: PropertiesSet


@dataclass
class Landblock:
    cells: dict[int, int] = field(default_factory=dict)   # cell -> dungeon id
    cell_positions: dict[int, object] = field(default_factory=dict)  # cell -> Position
    dungeon: int = 0                                     # block dungeon
    entities: list[Entity] = field(default_factory=list)
    links: list[Link] = field(default_factory=list)
    weenies: dict[int, Weenie] = field(default_factory=dict)
    properties: PropertiesSet | None = None


def _read_array(reader: Reader) -> list[int]:
    return [reader.u16() for _ in range(reader.u32())]


def _read_properties(reader: Reader, decoder) -> PropertiesSet:
    return decoder._read_set(reader)


def _read_entity(reader: Reader, decoder) -> Entity:
    flags = reader.u32()
    entity = Entity()
    if flags & 1:
        entity.did = reader.u32()
    if flags & 2:
        entity.type = reader.u32()
    if flags & 4:
        entity.iid = reader.u64()
    if flags & 8:
        entity.physics = reader.u32()
    if flags & 16:
        entity.position = (reader.f32(), reader.f32(), reader.f32())
        for _ in range(4):
            reader.f32()             # rotation
    if flags & 32:
        for _ in range(3):
            reader.f32()             # other vector
    if flags & 128:
        entity.properties = _read_properties(reader, decoder)
    if flags & 64:
        reader.u32()                 # unknown
    if flags & 256:
        entity.name = reader.pascal()
    if flags & 512:
        for _ in range(reader.vle()):
            reader.u32()             # referenced dids
    return entity


def _read_link(reader: Reader, decoder) -> Link:
    link = Link(name=reader.pascal(), iid=reader.u64(), to_iid=reader.u64(),
                from_iid=reader.u64(), type=reader.u32())
    link.properties = _read_properties(reader, decoder)
    if reader.u8():                  # cross-landblock link
        for _ in range(4):
            reader.u32()
    return link


def read_landblock(data: bytes, decoder) -> Landblock:
    reader = Reader(data)
    reader.u32()                     # record id
    flags = reader.u32()
    reader.u32()                     # size hint
    if flags & 2:                    # cross links: six 32-bit fields each
        for _ in range(reader.tsize()):
            for _ in range(6):
                reader.u32()
    if flags & 4:                    # header indices
        for _ in range(reader.tsize()):
            reader.u16()
            _read_array(reader)
    block = Landblock()
    if flags & 1:
        for _ in range(reader.tsize()):
            index = reader.u16()
            cell_position = read_position(reader)
            if cell_position is not None:
                block.cell_positions[index] = cell_position
            cell_flags = reader.u32()
            reader.u32()             # cell mesh
            for _ in range(reader.u32()):
                reader.u32()         # neighbour index
                reader.u16()         # cell index
                reader.u16()         # reverse neighbour index
                reader.u16()
                reader.u16()
                reader.u16()
                reader.u8()
            if cell_flags & 0x20:
                reader.u16()
                _read_array(reader)
                _read_array(reader)
                reader.u16()
            else:
                _read_array(reader)
                _read_array(reader)
            if cell_flags & 4:
                properties = _read_properties(reader, decoder)
                dungeon = properties.get('Dungeon_DID')
                if dungeon is not None and dungeon.value:
                    block.cells[index] = int(dungeon.value)
    reader.u32()                     # trailing zero
    block.entities = [_read_entity(reader, decoder) for _ in range(reader.u32())]
    block.links = [_read_link(reader, decoder) for _ in range(reader.u32())]
    block.properties = _read_properties(reader, decoder)
    dungeon = block.properties.get('Dungeon_DID')
    block.dungeon = int(dungeon.value) if dungeon is not None and dungeon.value else 0
    reader.u32()                     # trailing zero
    for _ in range(reader.tsize()):
        iid = reader.u64()
        block.weenies[iid] = Weenie(iid, _read_properties(reader, decoder))
    return block
