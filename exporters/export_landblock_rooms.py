"""The room of a landblock and of its cells.

A landblock info (`0x80200000 + region*0x10000 + blockX*0x100 + blockY` in
`client_cell_<region>.dat`) carries the cells; a cell may name its own dungeon
in its properties, and the block names one at the end of the record
(`Dungeon_DID`). This is what Companion's `landblocks.xml` keeps as `dungeonId`.

The record is parsed from start to end (cross links, indices, cells, entities,
links, block properties, weenies); the block's dungeon is its `Dungeon_DID`
property. Cell dungeons now match Companion's `landblocks.xml` for all 1,456
blocks with cells (15,781 dungeon ids).

    python3 exporters/export_landblock_rooms.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --output ../lotro-data/landblock-rooms.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.archive import DatArchive
from llb.dat.backend import source_for
from llb.dat.properties import PropertiesSet, Reader, read_position

BLOCK_INFO_BASE = 0x80200000


def read_array(reader):
    count = reader.u32()
    return [reader.u16() for _ in range(count)]


def read_array(reader):
    count = reader.u32()
    return [reader.u16() for _ in range(count)]


def read_properties(reader, decoder):
    return decoder._read_set(reader)


def read_entity(reader, decoder):
    """One static entity: flags decide which fields follow (EntityDescLoader)."""
    flags = reader.u32()
    if flags & 1:
        reader.u32()                 # did
    if flags & 2:
        reader.u32()                 # type (enum)
    if flags & 4:
        reader.u64()                 # iid
    if flags & 8:
        reader.u32()                 # physics object
    if flags & 16:
        for _ in range(7):           # position and rotation
            reader.f32()
    if flags & 32:
        for _ in range(3):           # other vector
            reader.f32()
    if flags & 128:
        read_properties(reader, decoder)
    if flags & 64:
        reader.u32()                 # unknown
    if flags & 256:
        reader.pascal()              # name
    if flags & 512:
        for _ in range(reader.vle()):
            reader.u32()             # referenced dids


def read_link(reader, decoder):
    reader.pascal()                  # world builder name
    reader.u64()                     # iid
    reader.u64()                     # to
    reader.u64()                     # from
    reader.u32()                     # link type
    read_properties(reader, decoder)
    if reader.u8():                  # cross-landblock link
        for _ in range(4):
            reader.u32()


def parse_rooms(data, decoder):
    """(block dungeon, {cell index: dungeon}) of one landblock info.

    The record follows Companion's `LandblockInfoLoader`: cross links, header
    indices, cells (a cell may name its own dungeon in its properties), static
    entities, entity links, block properties (the block's `Dungeon_DID`) and
    weenies. Parsing the whole record keeps every offset in step, so cells are
    read for every block, not only for those without links.
    """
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
            read_array(reader)
    cells = {}
    if flags & 1:
        for _ in range(reader.tsize()):
            index = reader.u16()
            read_position(reader)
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
                read_array(reader)
                read_array(reader)
                reader.u16()
            else:
                read_array(reader)
                read_array(reader)
            if cell_flags & 4:
                properties = read_properties(reader, decoder)
                dungeon = properties.get('Dungeon_DID')
                if dungeon is not None and dungeon.value:
                    cells[index] = int(dungeon.value)
    reader.u32()                     # trailing zero
    for _ in range(reader.u32()):    # static entities
        read_entity(reader, decoder)
    for _ in range(reader.u32()):    # entity links
        read_link(reader, decoder)
    properties = read_properties(reader, decoder)
    dungeon = properties.get('Dungeon_DID')
    block_dungeon = int(dungeon.value) if dungeon is not None and dungeon.value else 0
    reader.u32()                     # trailing zero
    for _ in range(reader.tsize()):  # weenies
        reader.u64()
        read_properties(reader, decoder)
    return block_dungeon, cells


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    source = source_for(args.client, ['en']).open()
    decoder = source.decoder
    regions = {}
    try:
        for path in sorted(args.client.glob('client_cell_*.dat')):
            region = int(path.stem.rsplit('_', 1)[1])
            archive = DatArchive(path).open()
            base = BLOCK_INFO_BASE + region * 0x10000
            ids = sorted(ident for ident in archive.index()
                         if base <= ident < base + 0x10000)
            blocks = {}
            for ident in ids:
                data = archive.read(ident)
                if data is None:
                    continue
                block_x = (ident - base) // 0x100
                block_y = (ident - base) % 0x100
                dungeon, cells = parse_rooms(data, decoder)
                if not dungeon and not cells:
                    continue
                blocks['%d,%d' % (block_x, block_y)] = {
                    'dungeon': dungeon,
                    'cells': {str(index): value for index, value in sorted(cells.items())},
                }
            archive.close()
            if blocks:
                regions[str(region)] = blocks
            print('region %d: %d rooms' % (region, len(blocks)), flush=True)
    finally:
        source.close()
    result = {'schema': 1, 'kind': 'landblock-rooms', 'regions': regions}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    temp.replace(args.output)
    print('landblock rooms: %d blocks -> %s'
          % (sum(len(value) for value in regions.values()), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
