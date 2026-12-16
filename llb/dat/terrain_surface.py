"""The height grids and the observed tag/level table of region 1's 3×3 patches."""
from __future__ import annotations

import math
import struct

from .heightmap import SIZE, height_map_id, read_height_map

PATCH_BASE = 0x80510000
BLOCK_SAMPLES = SIZE * SIZE
SAMPLE_BYTES = 5
GRID_END = 8 + 9 * BLOCK_SAMPLES * SAMPLE_BYTES
LEVEL_TABLE = GRID_END + 9 * 66 + 33
HEIGHT_SCALE = 2000 / 65535


def patch_id(x, y):
    return PATCH_BASE | ((x // 3 * 3) << 8) | (y // 3 * 3)


def read_levels(data, did):
    """Return all pairs in order; a tag may occur at several heights."""
    if len(data) <= LEVEL_TABLE or struct.unpack_from('<II', data) != (did, 9 * BLOCK_SAMPLES):
        raise ValueError(f'Invalid terrain patch {did:08X}')
    start = LEVEL_TABLE + 1
    end = start + data[LEVEL_TABLE] * 5
    if end + 4 > len(data):
        raise ValueError(f'Truncated level table in {did:08X}')
    levels = list(struct.iter_unpack('<Bf', data[start:end]))
    if any(not math.isfinite(level) for _, level in levels):
        raise ValueError(f'Invalid level in {did:08X}')
    return levels


def matched_heights(archive, data, x, y):
    """Read the landscape grid only after all 1,089 samples agree."""
    did = height_map_id(1, x, y)
    record = archive.read(did)
    if record is None:
        raise ValueError(f'Missing height record {did:08X}')
    values = read_height_map(record, did).values
    start = 8 + (x % 3 * 3 + y % 3) * BLOCK_SAMPLES * SAMPLE_BYTES
    for j in range(SIZE):
        for i in range(SIZE):
            sample = struct.unpack_from('<H', data, start + (j * SIZE + i) * SAMPLE_BYTES)[0]
            if sample != values[i * SIZE + j]:
                raise ValueError(f'Height mismatch in {did:08X} at {i},{j}')
    return did, values
