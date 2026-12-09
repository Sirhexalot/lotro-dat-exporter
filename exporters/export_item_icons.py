"""Export item icons from the client's surface DAT as lossless PNG files."""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import json
import struct
import sys
from pathlib import Path

import _path  # noqa: F401
from PIL import Image

from llb.dat.archive import DatArchive

HERE = Path(__file__).resolve().parents[1]
DEFAULT_CLIENT = Path((HERE / 'client.txt').read_text(encoding='utf-8').strip())
DEFAULT_ITEMS = Path.home() / '.cache/llb-catalogue/items.json'
DEFAULT_OUTPUT = HERE.parent / 'lotro-data/item-icons'
def icon_archives(client: Path) -> list[Path]:
    """Return candidate archives in priority order: surface first, highres last."""
    client = Path(client)
    candidates = [
        client / 'client_surface.dat',
        *sorted(client.glob('client_surface_aux_*.datx')),
        client / 'client_highres.dat',
        *sorted(client.glob('client_highres_aux_*.datx')),
    ]
    return [path for path in candidates if path.is_file()]


def decode_surface(data: bytes) -> Image.Image:
    """Decode the uncompressed LOTRO Surface header and its pixel payload."""
    if len(data) < 24:
        raise ValueError('surface record is shorter than its 24-byte header')
    _record_id, _class_index, width, height, image_format, length = struct.unpack_from(
        '<6I', data)
    if width <= 0 or height <= 0 or length > len(data) - 24:
        raise ValueError('invalid surface dimensions or payload length')
    payload = data[24:24 + length]
    if image_format == 21:  # D3DFMT_A8R8G8B8; byte order in DAT is BGRA
        if length != width * height * 4:
            raise ValueError('unexpected A8R8G8B8 payload length')
        return Image.frombytes('RGBA', (width, height), payload, 'raw', 'BGRA')
    if image_format == 20:  # D3DFMT_R8G8B8; byte order in DAT is BGR
        if length != width * height * 3:
            raise ValueError('unexpected R8G8B8 payload length')
        return Image.frombytes('RGB', (width, height), payload, 'raw', 'BGR').convert('RGBA')
    raise ValueError('unsupported LOTRO surface format %d' % image_format)


def load_icon_ids(items_path: Path, kind: str = 'items') -> list[int]:
    catalogue = json.loads(items_path.read_text(encoding='utf-8'))
    if kind == 'mounts':
        # A mount entry is one collectible with its size variants; each variant
        # may name another skill icon, but the entry's own icon is what the
        # collection panel shows.
        rows = catalogue.get('mounts') or []
        return sorted({int(icon) for entry in rows
                       for icon in (entry.get('icon'),
                                    *[variant.get('icon') for variant in entry.get('variants') or []])
                       if icon})
    items = catalogue.get('items', catalogue)
    return sorted({int(item['icon']) for item in items.values()
                   if isinstance(item, dict) and item.get('icon')})


def export(client: Path, items_path: Path, output: Path, limit: int | None = None,
           kind: str = 'items') -> int:
    ids = load_icon_ids(items_path, kind)
    if limit is not None:
        ids = ids[:limit]
    output.mkdir(parents=True, exist_ok=True)
    written = skipped = 0
    paths = icon_archives(client)
    if not paths:
        raise FileNotFoundError('No surface or highres DAT archives found in %s' % client)
    with ExitStack() as stack:
        archives = [(path, stack.enter_context(DatArchive(path).open())) for path in paths]
        resolved = {}
        missing = []
        for icon_id in ids:
            for path, archive in archives:
                if archive.entry(icon_id) is not None:
                    resolved[icon_id] = (path, archive)
                    break
            else:
                missing.append(icon_id)
        if missing:
            examples = ', '.join('%08X' % ident for ident in missing[:10])
            raise ValueError('%d icon records missing across %d archives (e.g. %s)' %
                             (len(missing), len(paths), examples))
        sources = {}
        for icon_id in ids:
            target = output / ('%d.png' % icon_id)
            if target.exists():
                skipped += 1
                continue
            path, archive = resolved[icon_id]
            data = archive.read(icon_id)
            if data is None:
                raise ValueError('icon record %08X disappeared from %s' % (icon_id, path))
            image = decode_surface(data)
            image.save(target, format='PNG')
            written += 1
            sources[path.name] = sources.get(path.name, 0) + 1
    print('%d icons written, %d existing skipped -> %s' % (written, skipped, output))
    for name, count in sources.items():
        print('  %s: %d' % (name, count))
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, default=DEFAULT_CLIENT)
    parser.add_argument('--items', type=Path, default=DEFAULT_ITEMS)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--kind', choices=('items', 'mounts'), default='items',
                        help='which catalogue file --items names')
    parser.add_argument('--limit', type=int, help='export only the first N distinct icon IDs')
    args = parser.parse_args()
    if args.limit is not None and args.limit < 0:
        parser.error('--limit must be non-negative')
    export(args.client, args.items, args.output, args.limit, args.kind)
    return 0


if __name__ == '__main__':
    sys.exit(main())
