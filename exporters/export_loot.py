"""Stage 1 for loot tables: the client's loot records with named elements.

The shared backend flattens array elements to bare values, which loses names
like `Agent_Class` inside `EntityFilter_Array`. This export decodes the
properties itself and keeps every element's property name.

    python3 exporters/export_loot.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ../lotro-data/loot-raw.json
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import source_for
from llb.dat.jsonout import json_string
from llb.dat.properties import (ArrayPropertyValue, PropertiesSet,
                                               PropertyValue, StringInfo)

LOOT_CLASSES = (1235, 1236, 1237, 1917, 1918, 2229, 2239, 2372, 3307, 3666)


def text_of(item, context):
    """A localized string as {"value", "texts", "key"}."""
    info = item.complement
    value, texts = context.value_and_texts(info) if context is not None else (None, {})
    return {'value': value, 'texts': texts,
            'key': ('key:%d:%d' % (info.data_id, info.token)
                    if info.literal is None else None)}


def serialize(item, context):
    """Keep property names on array elements and struct fields."""
    if isinstance(item, ArrayPropertyValue):
        return [{'name': child.definition.name, 'value': serialize(child, context)}
                for child in item.items]
    if isinstance(item.value, PropertiesSet):
        return {name: serialize(child, context)
                for name, child in item.value.values.items()}
    if isinstance(item.complement, StringInfo):
        return text_of(item, context)
    return item.value


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()
    ids = []
    with args.inventory.open(encoding='utf-8') as handle:
        for line in handle:
            parts = line.split()
            if len(parts) >= 2 and int(parts[1]) in LOOT_CLASSES:
                ids.append(parts[0].upper())
    ids.sort()
    if not ids:
        raise SystemExit('no loot records in %s' % args.inventory)
    source = source_for(args.client, args.languages.split(',')).open()
    records, missing = {}, []
    try:
        for ident in ids:
            record_id = int(ident, 16)
            data = source.archive.read(record_id + 0x09000000)
            if data is None:
                missing.append(ident)
                continue
            properties = source.decoder.decode(data)
            class_index = None
            head = source.archive.read_prefix(source.archive.entry(record_id), 8)
            if head and len(head) >= 8:
                import struct
                class_index = struct.unpack_from('<I', head, 4)[0]
            records[ident] = {
                'id': ident,
                'class_index': class_index,
                'properties': {name: serialize(child, source.context)
                               for name, child in properties.values.items()},
            }
    finally:
        source.close()
    result = {'schema': 1, 'kind': 'loot-raw', 'count': len(records),
              'missing': missing, 'records': records}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('loot records: %d -> %s (%d missing)'
          % (len(records), args.output, len(missing)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
