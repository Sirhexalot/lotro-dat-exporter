"""Which area a landblock belongs to.

The client stores one block map per (region, blockX, blockY) in
`client_map_<region>.dat`; a block map lists keys into a per-region property
descriptor, and the descriptor's `Area_DID` entry names the area of the block.
This is the table Companion's `landblocks.xml` is built from (minus the cells,
which the site does not need for an area).

    python3 exporters/export_landblocks.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --output ../lotro-data/landblock-areas.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.archive import DatArchive
from llb.dat.backend import source_for
from llb.dat.properties import Reader, read_value

BLOCK_MAP_BASE = 0x80100000
AREA_KEY = 268435469          # 0x1000000D, the descriptor key of Area_DID
DESCRIPTORS = {1: 0x18000000, 2: 0x18000014, 3: 0x18000015,
               4: 0x1800001A, 5: 0x1800001A, 6: 0x1800001E,
               14: 0x18000014, 15: 0x18000014}


def descriptor_areas(source, descriptor_id, registry):
    """The `Area_DID` values of one region descriptor, by list index."""
    data = source.archive_for(descriptor_id).read(descriptor_id)
    if data is None:
        return []
    reader = Reader(data)
    reader.u32()
    reader.u32()
    areas = []
    for _ in range(reader.tsize()):
        property_id = reader.u32()
        reader.u32()                 # echo
        reader.u32()                 # block map key
        reader.u8()                  # unknown
        count = reader.u32()
        for _ in range(count):
            value_id = reader.u32()
            definition = registry.get(value_id)
            value = read_value(reader, definition.type)
            if registry.get(property_id).name == 'Area_DID':
                areas.append(int(value))
    return areas


def read_region(client, region, areas):
    path = client / ('client_map_%d.dat' % region)
    if not path.is_file():
        return {}
    archive = DatArchive(path).open()
    blocks = {}
    try:
        for block_x in range(0x100):
            for block_y in range(0x100):
                data = archive.read(BLOCK_MAP_BASE + region * 0x10000
                                    + block_x * 0x100 + block_y)
                if data is None:
                    continue
                reader = Reader(data)
                reader.u32()
                index = None
                for _ in range(reader.tsize()):
                    key = reader.u32()
                    # The index is a 16-bit value: a one-byte read shifts every
                    # following pair (area 262 of the descriptor was lost that way).
                    value = reader.u16()
                    if key == AREA_KEY:
                        index = value
                if index is not None and index < len(areas):
                    blocks['%d,%d' % (block_x, block_y)] = areas[index]
    finally:
        archive.close()
    return blocks


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    regions = {}
    source = source_for(args.client, ['en']).open()
    try:
        registry = source.decoder.registry
        for region, descriptor in sorted(DESCRIPTORS.items()):
            areas = descriptor_areas(source, descriptor, registry)
            if not areas:
                continue
            blocks = read_region(args.client, region, areas)
            if blocks:
                regions[str(region)] = blocks
    finally:
        source.close()
    result = {'schema': 1, 'kind': 'landblock-areas',
              'base': BLOCK_MAP_BASE, 'key': AREA_KEY,
              'regions': regions}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('landblock areas: %d regions, %d blocks -> %s'
          % (len(regions), sum(len(value) for value in regions.values()), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
