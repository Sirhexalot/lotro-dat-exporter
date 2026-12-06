"""Where every NPC, creature and object stands, from the client's geo record.

One JSON line per position: did, layer (0 = world), region, block, cell and the
map coordinates. The record is the same one the quest target positions come from.

    python3 exporters/export_positions.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --output ../lotro-data/did-positions/positions.jsonl
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import sys
from pathlib import Path

from lotro_dat_exporter.dat.backend import DatSource
from lotro_dat_exporter.dat.geo import GEO_ATTRIBUTE, positions_jsonl
from lotro_dat_exporter.dat.wstate import (CLASS_LIBRARY_ID, decode_wstate,
                                           load_classes_registry)

GEO_RECORD_ID = 0x70019558


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=Path('positions.jsonl'))
    args = parser.parse_args()

    with DatSource(args.client, ['en']) as source:
        registry = load_classes_registry(source.archive.read(CLASS_LIBRARY_ID))
        data_set = decode_wstate(source.archive.read(GEO_RECORD_ID), registry)
        instance = data_set.value_for_orphan()
        if instance is None:
            raise SystemExit('No geo data decoded')
        geo = instance.get(GEO_ATTRIBUTE)
        text = positions_jsonl(geo)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding='utf-8')
    count = text.count('\n')
    print('positions: %d, content layers: %d' % (count, len(geo.layers)),
          file=sys.stderr)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
