"""Build the neutral water areas shard from the reviewed region 1 export."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .. import __version__
from ..dat.terrain_surface import HEIGHT_SCALE
from .format import write_json

SCHEMA = 1

def build(raw):
    if (raw.get('schema'), raw.get('kind'), raw.get('region')) != (SCHEMA, 'water-areas-raw', 1):
        raise ValueError('Expected the schema-1 region 1 water export')
    if raw.get('resolution') != 200:
        raise ValueError('Expected native 200×200 masks')
    records = {}
    for row in raw['water_areas']:
        ident = row['id']
        if ident in records or row['region'] != raw['region']:
            raise ValueError(f'Unexpected water area identity: {ident}')
        blocks = row.get('blocks')
        source = row['source']
        if row['outline_status'] == 'unresolved':
            if row['confidence'] != 'candidate' or 'blocks' in row:
                raise ValueError(f'{ident}: unresolved water must have no renderable outline')
        elif not blocks or row['confidence'] != 'supported' or row['outline_status'] not in (
                'partial', 'reviewed_extent'):
            raise ValueError(f'{ident}: invalid reviewed outline')
        patches = {r['id'] for r in source['records']
                   if [source['level_tag'], row['water_height']] in r['pairs']}
        if not patches or source['matching_samples_per_block'] != 1089:
            raise ValueError(f'{ident}: missing DAT evidence')
        for key, block in (blocks or {}).items():
            end, total = 0, 0
            for start, length in block['runs']:
                if (type(start) is not int or type(length) is not int or start < end
                        or length < 1 or start + length > raw['resolution'] ** 2):
                    raise ValueError(f'{ident}/{key}: invalid mask runs')
                end = start + length
                total += length
            if (not total or total != block['wet_pixels'] or block['patch_id'] not in patches
                    or source['height_records'].get(key) != block['height_record_id']
                    or key in row.get('withheld_blocks', ())):
                raise ValueError(f'{ident}/{key}: mask does not match the reviewed extent')
        records[ident] = row
    if len(records) != raw['count']:
        raise ValueError('Water area count mismatch')
    return {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'water-areas',
            'count': len(records), 'region': raw['region'],
            'radar_version': raw['radar_version'], 'height_blocks': raw['height_blocks'],
            'radar_blocks': raw['radar_blocks'], 'resolution': raw['resolution'],
            'height_sample_scale': HEIGHT_SCALE, 'height_interpolation': 'north-east-to-south-west',
            'mask_encoding': 'north-up-row-major-runs', 'water_areas': records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    data = build(json.loads(args.source.read_text(encoding='utf-8')))
    write_json(args.output, data)
    print(f'{data["count"]} water areas -> {args.output}')


if __name__ == '__main__':
    main()
