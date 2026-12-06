"""What the archives actually contain: every WState candidate and its class.

The directory tells what the archive holds; a WState candidate carries the class
index at offset 4 of its record.
"""
from __future__ import annotations

import struct

from .archive import DatArchive

WSTATE_LOW = 0x70000000
WSTATE_HIGH = 0x77FFFFFF


def wstate_inventory(archive: DatArchive) -> tuple[list[tuple[int, int]], dict[str, int]]:
    """-> (rows of (id, class index), count per top byte over every entry)."""
    entries = {entry.file_id: entry for entry in archive.iter_entries()}
    prefixes: dict[str, int] = {}
    for file_id in entries:
        key = '%02X' % (file_id >> 24)
        prefixes[key] = prefixes.get(key, 0) + 1
    rows = []
    for file_id in sorted(entries):
        if not WSTATE_LOW <= file_id <= WSTATE_HIGH:
            continue
        head = archive.read_prefix(entries[file_id], 8)
        if len(head) < 8:
            continue
        rows.append((file_id, struct.unpack_from('<I', head, 4)[0]))
    return rows, prefixes
