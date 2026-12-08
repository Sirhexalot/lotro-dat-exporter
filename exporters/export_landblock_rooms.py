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
from llb.dat.landblock import read_landblock

BLOCK_INFO_BASE = 0x80200000


def parse_rooms(data, decoder):
    """(block dungeon, {cell index: dungeon}) of one landblock info."""
    block = read_landblock(data, decoder)
    return block.dungeon, block.cells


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
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('landblock rooms: %d blocks -> %s'
          % (sum(len(value) for value in regions.values()), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
