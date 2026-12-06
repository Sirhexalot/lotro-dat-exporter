"""Landblock height maps.

A height map is stored at `0x80000000 + region * 0x10000 + blockX * 0x100 +
blockY` in the `client_cell_<region>.dat` archives: the record id (checked by
the client), a version word, a zero word and a prefixed array of 33 × 33
`uint16` samples, row by row. A sample is a height in 1/32768 units; one cell
of the block is 160 units wide, so samples sit every 5 units.

The client only needs the centre sample (16, 16) to tell whether an entity
position lies below the landscape, and that is what decides the parent zone of
a point without a cell (`llb.dat.landblock`, Companion's
`Landblock.getParentData`).
"""
from dataclasses import dataclass

from .properties import Reader

HEIGHT_MAP_BASE = 0x80000000
SIZE = 33
SCALE = 32768.0


@dataclass
class HeightMap:
    values: list[int]

    @property
    def center_height(self) -> float:
        return self.height_at(16, 16)

    def height_at(self, i: int, j: int) -> float:
        i = min(max(i, 0), SIZE - 1)
        j = min(max(j, 0), SIZE - 1)
        return self.values[i * SIZE + j] / SCALE

    def height(self, x: float, y: float) -> float:
        """Average height around (x, y), as the client samples it."""
        i = int(x / 5.0)
        j = int(y / 5.0)
        return (self.height_at(i, j) + self.height_at(i + 1, j)
                + self.height_at(i, j + 1) + self.height_at(i + 1, j + 1)) / 4.0


def height_map_id(region: int, block_x: int, block_y: int) -> int:
    return HEIGHT_MAP_BASE + region * 0x10000 + block_x * 0x100 + block_y


def read_height_map(data: bytes, expected_id: int | None = None) -> HeightMap:
    reader = Reader(data)
    identifier = reader.u32()
    if expected_id is not None and identifier != expected_id:
        raise ValueError('height map id %#x, expected %#x'
                         % (identifier, expected_id))
    reader.u32()                      # version
    if reader.u32() != 0:
        raise ValueError('unexpected height map marker')
    count = reader.u32()
    if count != SIZE * SIZE:
        raise ValueError('height map has %d samples' % count)
    return HeightMap([reader.u16() for _ in range(count)])
