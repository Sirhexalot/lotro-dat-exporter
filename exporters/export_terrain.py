"""Export the client's radar terrain tiles without Java.

Ported from `ExportTerrain.java` (website) and its provider
`DatRadarImageProvider`:

- A block's properties live in `client_cell_<region>.dat` under the logical id
  `0x80400000 + region*0x10000 + x*256 + y`.
- `UI_Map_GameMap` carries `UI_Map_MapImage`, the image id of the 200x200 radar
  tile; the image itself is a surface record (format 500 JPEG).
- Output and resume behaviour are the same as the Java tool: `r<region>/<y>_<x>.png`
  plus `tiles.jsonl`, one compact JSON object per request.

    python3 exporters/export_terrain.py --client CLIENT --requests requests.tsv \
        --output ~/.cache/llb-terrain/<version>/raw
"""
from __future__ import annotations

import _path  # noqa: F401

import argparse
from contextlib import ExitStack
import json
import sys
from pathlib import Path

from llb.dat.archive import DatArchive
from llb.dat.backend import DatSource
from export_map_images import decode_map_image, image_archives

CLIENT = Path.home() / 'Applications/Games/Der Herr der Ringe Online'


def surface_archives(client: Path):
    """The archives that carry radar images, opened once by the caller."""
    return [DatArchive(path).open() for path in image_archives(client, 'de')]


def image_id(source, cell_archive, region, x, y):
    did = 0x80400000 + region * 0x10000 + (x << 8) + y
    data = cell_archive.read(did)
    if data is None:
        return None, 'record missing'
    properties = source.decoder.decode(data)
    game_map = properties.get('UI_Map_GameMap')
    if game_map is None:
        return None, 'no UI_Map_GameMap'
    image = game_map.value.get('UI_Map_MapImage') if game_map.value else None
    return (image.value if image is not None else None), None


def export(client: Path, requests: Path, output: Path, limit: int | None = None) -> dict:
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    manifest = output / 'tiles.jsonl'
    done = set()
    if manifest.is_file():
        for line in manifest.read_text(encoding='utf-8').splitlines():
            if '"key"' in line:
                done.add(json.loads(line)['key'])

    rows = [line.split('\t') for line in requests.read_text(encoding='utf-8').splitlines()
            if line.strip()]
    if limit:
        rows = rows[:limit]

    counters = {'written': 0, 'existing': 0, 'missing': 0, 'skipped': 0}
    with DatSource(client, ['de']) as source, ExitStack() as stack:
        archives = [stack.enter_context(DatArchive(path)) for path in image_archives(client, 'de')]
        cells = {}
        with manifest.open('a', encoding='utf-8') as manifest_file:
            for number, (region, x, y) in enumerate(rows):
                region, x, y = int(region), int(x), int(y)
                key = '%d/%d/%d' % (region, x, y)
                if key in done:
                    counters['skipped'] += 1
                    continue
                if region not in cells:
                    path = client / ('client_cell_%d.dat' % region)
                    cells[region] = stack.enter_context(DatArchive(path)) if path.is_file() else None
                cell = cells[region]
                image_id_value = None
                if cell is not None:
                    image_id_value, _reason = image_id(source, cell, region, x, y)
                row = {'key': key, 'region': region, 'x': x, 'y': y}
                image = None
                if image_id_value:
                    for archive in archives:
                        data = archive.read(image_id_value)
                        if data:
                            image = decode_map_image(data)
                            break
                if image is None:
                    row['available'] = False
                    counters['missing'] += 1
                else:
                    directory = output / ('r%d' % region)
                    directory.mkdir(parents=True, exist_ok=True)
                    image.save(directory / ('%d_%d.png' % (y, x)), 'PNG')
                    row.update(available=True, width=image.width, height=image.height)
                    counters['written'] += 1
                manifest_file.write(json.dumps(row, separators=(',', ':')) + '\n')
                manifest_file.flush()
                if (number + 1) % 1000 == 0:
                    print('processed %d: %s' % (number + 1, counters), flush=True)
    return counters


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, default=CLIENT)
    parser.add_argument('--requests', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--limit', type=int, default=None)
    args = parser.parse_args()
    counters = export(args.client, args.requests, args.output, args.limit)
    print('finished: %s' % counters)
    return 0


if __name__ == '__main__':
    sys.exit(main())
