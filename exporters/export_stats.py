"""Dump the client's property metadata, the table behind the stat labels.

The list lives at 1879048724; each entry names a property id, its key, its type
and whether it is shown as a percentage. Names come from every installed
language.

    python3 exporters/export_stats.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --output ../lotro-data/stats-raw.jsonl
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
from pathlib import Path

from lotro_dat_exporter.dat.backend import DatSource
from lotro_dat_exporter.dat.jsonout import json_string
from lotro_dat_exporter.dat.properties import DBPROPERTIES_OFFSET, TYPE_NAMES

STATS_INDEX = 1879048724
NEVER_PERCENTAGE = 268460448


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, default=None,
                        help='Unused; the reader is Python now')
    parser.add_argument('--languages', default='en,de,fr')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    languages = sorted(args.languages.split(','))

    lines = []
    with DatSource(args.client, languages) as source:
        decoder = source.decoder
        index = decoder.decode(source.archive.read(STATS_INDEX + DBPROPERTIES_OFFSET))
        ids = index.get('PropertyMetaData_PropertyMetaDataList')
        if ids is None:
            raise SystemExit('No metadata list in record %d' % STATS_INDEX)
        for metadata_id in ids.value:
            data = source.archive.read(metadata_id + DBPROPERTIES_OFFSET)
            if data is None:
                continue
            properties = decoder.decode(data)
            property_value = properties.get('PropertyMetaData_Property')
            if property_value is None:
                continue
            property_id = property_value.value
            definition = decoder.registry.get(property_id)
            if definition is None:
                continue
            name_value = properties.get('PropertyMetaData_Name')
            info = name_value.complement if name_value is not None else None
            percentage = properties.get('PropertyMetaData_DisplayAsPercentage')
            is_percentage = percentage is not None and percentage.value == 1
            if property_id == NEVER_PERCENTAGE:
                is_percentage = False
            names = []
            for locale in languages:
                text = source.context.text_for(info, locale) if info is not None else None
                names.append('%s:%s' % (json_string(locale),
                                        'null' if text is None else json_string(text)))
            lines.append('{"metadata_id":%d,"id":%d,"key":%s,"type":%s,'
                         '"percentage":%s,"names":{%s}}'
                         % (metadata_id, property_id, json_string(definition.name),
                            json_string(TYPE_NAMES.get(definition.type, str(definition.type))),
                            'true' if is_percentage else 'false', ','.join(names)))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(''.join(line + '\n' for line in lines), encoding='utf-8')
    print('written %d' % len(lines))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
