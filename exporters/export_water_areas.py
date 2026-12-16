"""Export the reviewed region 1 water areas from DATs and native radar tiles."""
from __future__ import annotations

import _path  # noqa: F401

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from llb.catalogue.format import write_json
from llb.dat.archive import DatArchive
from llb.dat.terrain_surface import BLOCK_SAMPLES, HEIGHT_SCALE, LEVEL_TABLE
from llb.dat.terrain_surface import matched_heights, patch_id, read_levels

EVIDENCE = Path(__file__).with_name('water_areas_evidence.json')
RESOLUTION = 200
SCHEMA = 1
NEIGHBOURS = np.ones((3, 3), dtype=bool)


def interpolate(values):
    """Reproduce the radar comparison's north-east to south-west diagonal."""
    heights = np.asarray(values, dtype=float).reshape(33, 33).T[::-1]
    points = (np.indices((RESOLUTION, RESOLUTION)) + .5) * 32 / RESOLUTION
    y, x = np.floor(points).astype(int)
    dy, dx = points - [y, x]
    a, b = heights[y, x], heights[y, x + 1]
    c, d = heights[y + 1, x], heights[y + 1, x + 1]
    return np.where(dx + dy <= 1, a + (b - a) * dx + (c - a) * dy,
                    d + (c - d) * (1 - dx) + (b - d) * (1 - dy)) * HEIGHT_SCALE


def radar_mask(path, rule):
    with Image.open(path) as image:
        if image.size != (RESOLUTION, RESOLUTION):
            raise ValueError(f'Unexpected radar dimensions: {path}')
        radar = np.asarray(image.convert('RGB'))
    if 'outline' in rule:
        outline = Image.new('1', (RESOLUTION, RESOLUTION))
        ImageDraw.Draw(outline).polygon([tuple(point) for point in rule['outline']], fill=1)
        return np.asarray(outline), 'traced_radar_outline'
    if rule['radar_mask'] == 'near_black':
        return radar.max(axis=2) <= 22, 'near_black_radar'
    if rule['radar_mask'] == 'brown_dark':
        red, green, blue = radar.transpose(2, 0, 1)
        return ((red <= 29) & (green <= 30) & (blue <= 19) & (red >= blue)), 'dark_brown_radar'
    raise ValueError(f'Unknown radar reference rule: {rule}')


def coverage(candidate, reference):
    return {'pixels': candidate.size, 'candidate': int(candidate.sum()),
            'reference': int(reference.sum()), 'intersection': int((candidate & reference).sum()),
            'union': int((candidate | reference).sum())}


def runs(mask):
    """Flat north-to-south rows, west to east, encoded as [start, length] runs."""
    edges = np.flatnonzero(np.diff(mask.ravel(), prepend=False, append=False))
    return [[int(start), int(end - start)] for start, end in edges.reshape(-1, 2)]


def area(archive, radar, entry):
    west, south, east, north = entry['blocks']
    w, h = (east - west + 1) * RESOLUTION, (north - south + 1) * RESOLUTION
    candidate = np.zeros((h, w), dtype=bool)
    sampled = {}
    patches = {}
    checked = {}
    digest = hashlib.sha256()
    tag, height = entry['tag'], entry['height']
    probes = {rule['block'] for rule in entry['checks']}
    for y in range(north, south - 1, -1):
        for x in range(west, east + 1):
            key = f'{y}_{x}'
            did = patch_id(x, y)
            if did not in patches:
                data = archive.read(did)
                patches[did] = (data, read_levels(data, did) if data else [])
            data, levels = patches[did]
            if (tag, height) not in levels:
                continue
            height_did, values = matched_heights(archive, data, x, y)
            py, px = (north - y) * RESOLUTION, (x - west) * RESOLUTION
            window = np.s_[py:py + RESOLUTION, px:px + RESOLUTION]
            terrain = interpolate(values)
            candidate[window] = terrain < height
            checked[key] = (did, height_did, window)
            if key in probes:
                sampled[key] = terrain
            digest.update(bytes((x, y)))
            digest.update(np.asarray(values, dtype='<u2').tobytes())
            digest.update(json.dumps(levels, separators=(',', ':')).encode('ascii') + b'\0')
    if probes - checked.keys():
        raise ValueError(f'{entry["id"]}: selected record pair missing at {sorted(probes - checked.keys())}')

    checks = []
    for rule in entry['checks']:
        key = rule['block']
        path = radar / f'{key}.webp'
        reference, method = radar_mask(path, rule)
        check = {'block': key, 'reference_method': method,
                 'radar_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                 **coverage(sampled[key] < height, reference)}
        counts = [check[name] for name in ('candidate', 'reference', 'intersection')]
        if counts != rule['expected_counts']:
            raise ValueError(f'{entry["id"]}/{key}: radar comparison changed to {counts}; review the evidence')
        if rule.get('other_heights'):
            check['other_heights'] = [{'height': other, **coverage(sampled[key] < other, reference)}
                                      for other in rule['other_heights']]
        checks.append(check)

    blocks, missing_shore = {}, []
    if 'seed' in entry:
        x, y, px, py = entry['seed']
        labels, _ = ndimage.label(candidate, NEIGHBOURS)
        component = labels[(north - y) * RESOLUTION + py, (x - west) * RESOLUTION + px]
        if not component:
            raise ValueError(f'{entry["id"]}: seed is outside the matched component')
        wet = labels == component
        if any(edge.any() for edge in (wet[0], wet[-1], wet[:, 0], wet[:, -1])):
            raise ValueError(f'{entry["id"]}: wet component reaches the reviewed rectangle boundary')
        for key, (did, height_did, window) in checked.items():
            mask = wet[window]
            if not mask.any():
                continue
            if key in entry['omit_blocks']:
                missing_shore.append(key)
                continue
            path = radar / f'{key}.webp'
            digest.update(key.encode('ascii') + b'\0')
            digest.update(hashlib.sha256(path.read_bytes()).digest())
            blocks[key] = {'patch_id': f'{did:08X}', 'height_record_id': f'{height_did:08X}',
                           'wet_pixels': int(mask.sum()), 'runs': runs(mask)}

    for check in checks:
        digest.update(bytes.fromhex(check['radar_sha256']))
    signature = digest.hexdigest()
    if signature != entry['sha256']:
        raise ValueError(f'{entry["id"]}: reviewed input changed (SHA-256 {signature}); review before exporting')
    return {
        'id': entry['id'], 'region': 1, 'water_height': height,
        'confidence': 'supported' if blocks else 'candidate',
        'outline_status': ('partial' if missing_shore else 'reviewed_extent') if blocks else 'unresolved',
        'source': {
            'archive': 'client_cell_1.dat',
            'search_bounds': entry['blocks'],
            'level_table_offset': LEVEL_TABLE, 'level_tag': tag,
            'records': [{'id': f'{did:08X}', 'pairs': [list(pair) for pair in levels]}
                        for did, (_, levels) in sorted(patches.items()) if (tag, height) in levels],
            'height_records': {key: f'{did:08X}' for key, (_, did, _) in checked.items()},
            'matching_samples_per_block': BLOCK_SAMPLES,
            'evidence_sha256': signature,
        },
        'radar_checks': checks,
        **({'seed': entry['seed'], 'blocks': blocks} if blocks else {}),
        **({'withheld_blocks': missing_shore} if missing_shore else {}),
    }


def export(client, radar):
    evidence = json.loads(EVIDENCE.read_text(encoding='utf-8'))
    with DatArchive(client / 'client_cell_1.dat') as archive:
        rows = [area(archive, radar, entry) for entry in evidence['water_areas']]
        height_blocks = sum(did >> 16 == 0x8001 for did in archive.index())
    return {'schema': SCHEMA, 'kind': 'water-areas-raw', 'count': len(rows),
            'region': evidence['region'], 'radar_version': evidence['radar_version'],
            'height_blocks': height_blocks, 'radar_blocks': len(list(radar.glob('*.webp'))),
            'resolution': RESOLUTION, 'water_areas': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--radar', type=Path, required=True, help='Native 200 px region 1 WebP directory')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    data = export(args.client, args.radar)
    write_json(args.output, data)
    print(f'{data["count"]} water areas -> {args.output}')


if __name__ == '__main__':
    main()
