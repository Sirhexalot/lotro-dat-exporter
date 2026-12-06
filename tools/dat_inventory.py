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
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lotro_dat_exporter.dat import DatArchive
from lotro_dat_exporter.dat.inventory import wstate_inventory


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
        rows, prefixes = wstate_inventory(archive)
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
