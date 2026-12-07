"""Export map and interior images from the client's Surface DAT records."""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import io
import json
import struct
import sys
from pathlib import Path

import _path  # noqa: F401
from PIL import Image

from llb.dat.archive import DatArchive

HERE = Path(__file__).resolve().parents[1]
DEFAULT_CLIENT = Path((HERE / 'client.txt').read_text(encoding='utf-8').strip())
DEFAULT_DEFINITIONS = HERE.parent / 'lotro-data/map-definitions.json'
DEFAULT_OUTPUT = HERE.parent / 'lotro-data/map-images'
LANGUAGES = ('de', 'en', 'fr')


def image_archives(client: Path, language: str) -> list[Path]:
    """Return image archives in the same resolution order as Companion."""
    local_name = {'de': 'De', 'en': 'English', 'fr': 'Fr'}[language]
    candidates = [
        client / 'client_highres.dat',
        *sorted(client.glob('client_highres_aux_*.datx')),
        client / 'client_surface.dat',
        *sorted(client.glob('client_surface_aux_*.datx')),
        client / ('client_local_%s.dat' % local_name),
    ]
    return [path for path in candidates if path.is_file()]


def decode_map_image(data: bytes) -> Image.Image:
    """Decode a class-15 Surface record containing JPEG (format 500)."""
    if len(data) < 24:
        raise ValueError('surface record is shorter than its 24-byte header')
    _record_id, class_index, _width, _height, image_format, length = \
        struct.unpack_from('<6I', data)
    if class_index != 15:
        raise ValueError('expected Surface class 15, found class %d' % class_index)
    if image_format != 500:
        raise ValueError('unsupported map surface format %d' % image_format)
    if length <= 0 or length > len(data) - 24:
        raise ValueError('invalid JPEG payload length')
    payload = data[24:24 + length]
    if not payload.startswith(b'\xff\xd8'):
        raise ValueError('format-500 payload does not start with JPEG SOI')
    try:
        with Image.open(io.BytesIO(payload)) as source:
            source.load()
            return source.convert('RGB')
    except Exception as exc:
        raise ValueError('could not decode format-500 JPEG payload') from exc


def load_image_ids(definitions: Path) -> list[int]:
    """Collect distinct image resource IDs from landscape and interior maps."""
    records = json.loads(definitions.read_text(encoding='utf-8'))
    return sorted({
        int(entry['image'])
        for section in ('maps', 'interiors')
        for entry in records.get(section, [])
        if entry.get('image')
    })


def export(client: Path, definitions: Path, output: Path, language: str,
           limit: int | None = None) -> int:
    ids = load_image_ids(definitions)
    if limit is not None:
        ids = ids[:limit]
    output.mkdir(parents=True, exist_ok=True)
    paths = image_archives(client, language)
    if not paths:
        raise FileNotFoundError('No image DAT archives found in %s' % client)
    written = skipped = 0
    with ExitStack() as stack:
        archives = [(path, stack.enter_context(DatArchive(path).open()))
                    for path in paths]
        for image_id in ids:
            target = output / ('%d.png' % image_id)
            if target.exists():
                skipped += 1
                continue
            for path, archive in archives:
                if archive.entry(image_id) is not None:
                    data = archive.read(image_id)
                    if data is None:
                        raise ValueError('image record %08X disappeared from %s'
                                         % (image_id, path))
                    image = decode_map_image(data)
                    image.save(target, format='PNG')
                    written += 1
                    break
            else:
                raise ValueError('image record %08X missing from all %d archives'
                                 % (image_id, len(paths)))
    print('%d images written, %d existing skipped -> %s'
          % (written, skipped, output))
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, default=DEFAULT_CLIENT)
    parser.add_argument('--definitions', type=Path, default=DEFAULT_DEFINITIONS)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--language', choices=LANGUAGES, required=True)
    parser.add_argument('--limit', type=int, help='export only the first N image IDs')
    args = parser.parse_args()
    if args.limit is not None and args.limit < 0:
        parser.error('--limit must be non-negative')
    export(args.client, args.definitions, args.output / args.language,
           args.language, args.limit)
    return 0


if __name__ == '__main__':
    sys.exit(main())
