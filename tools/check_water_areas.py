#!/usr/bin/env python3
"""Reproduce the region 1 DAT/radar comparisons and verify a water catalogue shard."""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'exporters'))
from export_water_areas import export  # noqa: E402
from llb.catalogue.water_areas import build  # noqa: E402


def report(row):
    print(f'{row["id"]}  {row["water_height"]:.5f}  {row["outline_status"]}')
    print('  block        candidate     radar      both       IoU    reference')
    for check in row['radar_checks']:
        measurements = [('', check), *((f'@{other["height"]:.2f}', other)
                                       for other in check.get('other_heights', []))]
        for suffix, sample in measurements:
            size = sample['pixels']
            pct = [100 * sample[key] / size for key in ('candidate', 'reference', 'intersection')]
            iou = 100 * sample['intersection'] / sample['union']
            print(f'  {check["block"] + suffix:<13} {pct[0]:8.2f}% {pct[1]:8.2f}%'
                  f' {pct[2]:8.2f}% {iou:8.2f}%   {check["reference_method"]}')
    blocks = row.get('blocks', {})
    size = len(json.dumps(row, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
    print(f'  {len(blocks)} mask blocks, {sum(b["wet_pixels"] for b in blocks.values()):,}'
          f' pixels, {size:,} bytes (compact JSON record)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--radar', type=Path, required=True)
    parser.add_argument('--catalogue', type=Path, required=True)
    args = parser.parse_args()
    original = args.catalogue.read_bytes()
    if args.catalogue.suffix == '.gz':
        original = gzip.decompress(original)
    found = json.loads(original)
    expected = build(export(args.client, args.radar))
    # Generator version is build provenance, not water data; allow a packed
    # shard from another checkout with the same evidence.
    found.pop('generator_version', None)
    expected.pop('generator_version', None)
    if found != expected:
        raise SystemExit('Water shard differs from the reproduced DAT/radar evidence')
    for row in expected['water_areas'].values():
        report(row)
    print(f'OK: {len(original):,} bytes, {expected["height_blocks"]:,} region 1 height records,'
          f' {expected["radar_blocks"]:,} native radar tiles')


if __name__ == '__main__':
    main()
