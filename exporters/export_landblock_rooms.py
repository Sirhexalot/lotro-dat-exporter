"""The room of a landblock and of its cells.

A landblock info (`0x80200000 + region*0x10000 + blockX*0x100 + blockY` in
`client_cell_<region>.dat`) carries the cells; a cell may name its own dungeon
in its properties, and the block names one at the end of the record
(`Dungeon_DID`). This is what Companion's `landblocks.xml` keeps as `dungeonId`.

The record mixes cells, entities and weenies, so the cells are parsed from the
front and the block's dungeon is searched for by its property signature
(`property id, echo, value`) behind the cell section.

    python3 exporters/export_landblock_rooms.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --output ../lotro-data/landblock-rooms.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
import struct
from pathlib import Path

from llb.dat.archive import DatArchive
from llb.dat.backend import source_for
from llb.dat.properties import PropertiesSet, Reader, read_position

BLOCK_INFO_BASE = 0x80200000
DUNGEON_DID = 1573
DUNGEON_PATTERN = struct.pack('<II', DUNGEON_DID, DUNGEON_DID)


def read_array(reader):
    count = reader.u32()
    return [reader.u16() for _ in range(count)]


def parse_rooms(data, decoder):
    """(block dungeon, {cell index: dungeon}) of one landblock info."""
    reader = Reader(data)
    reader.u32()                 # record id
    flags = reader.u32()
    reader.u32()                 # size hint
    if flags & 2:
        for _ in range(reader.tsize()):
            for _ in range(6):
                reader.u32()
    if flags & 4:
        for _ in range(reader.tsize()):
            reader.u16()
            read_array(reader)
    cells = {}
    if flags & 1:
        for _ in range(reader.tsize()):
            index = reader.u16()
            read_position(reader)
            cell_flags = reader.u32()
            reader.u32()         # cell mesh
            for _ in range(reader.u32()):
                reader.u32()
                reader.u16()
                reader.u16()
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
                properties = PropertiesSet()
                for _ in range(reader.tsize()):
                    properties.add(decoder._read_property(reader, True))
                dungeon = properties.get('Dungeon_DID')
                if dungeon is not None and dungeon.value:
                    cells[index] = int(dungeon.value)
    block_dungeon = 0
    position = data.find(DUNGEON_PATTERN, reader.pos)
    if position >= 0 and position + 12 <= len(data):
        block_dungeon = struct.unpack_from('<I', data, position + 8)[0]
        if not (block_dungeon == 0 or 0x70000000 <= block_dungeon <= 0x77FFFFFF):
            block_dungeon = 0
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
