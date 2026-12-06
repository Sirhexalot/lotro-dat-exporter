#!/usr/bin/env python3
"""Inventory the real archive entries of a LOTRO client.

Same job as `DatInventory.java`: walk the directory tree of
`client_gamelogic.dat` and print every WState candidate with the class index the
client stored at offset 4. No guessed ID range, only what the archive holds.

Usage:
    python3 tools/dat_inventory.py --client "…/Der Herr der Ringe Online" > inventory.tsv
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lotro_dat_exporter.dat import DatArchive

WSTATE_LOW = 0x70000000
WSTATE_HIGH = 0x77FFFFFF


def inventory(archive: DatArchive) -> tuple[list[tuple[int, int]], dict[str, int]]:
    """-> (rows of (id, class), count per top byte over every archive entry)."""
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True,
                        help='LOTRO client directory with client_gamelogic.dat')
    parser.add_argument('--archive', default='client_gamelogic.dat',
                        help='Archive file name inside the client directory')
    parser.add_argument('--output', type=Path, default=None,
                        help='Write the inventory here instead of stdout')
    args = parser.parse_args()

    path = args.client / args.archive
    if not path.is_file():
        parser.exit(1, 'Archive not found: %s\n' % path)

    with DatArchive(path) as archive:
        total = len(archive.index())
        rows, prefixes = inventory(archive)
        text = ''.join('%08X\t%d\n' % row for row in rows)

    if args.output:
        args.output.write_text(text, encoding='utf-8')
    else:
        sys.stdout.write(text)

    summary = ', '.join('%s=%d' % item for item in sorted(prefixes.items()))
    print('Archive entries=%d WState candidates=%d prefixes={%s}'
          % (total, len(rows), summary), file=sys.stderr)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
