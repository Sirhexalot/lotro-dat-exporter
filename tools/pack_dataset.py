#!/usr/bin/env python3
"""Pack a catalogue build into the data repository, one gzip file per shard.

The repository keeps one directory per build (`2026-12-07/`) with the same
files as the build, gzipped and pinned by size and SHA-256. A build's manifest
also names its group, so a consumer can fetch only the part it needs.

    python3 tools/pack_dataset.py --source ~/.cache/llb-catalogue
    python3 tools/pack_dataset.py --source /tmp/build --dataset ../lotro-data-catalogue \
        --date 2026-12-07

Gzip is written with mtime 0, so the same input gives the same bytes.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from llb import __version__  # noqa: E402

DATASET = ROOT.parent / 'lotro-data-catalogue'
# Inputs of a stage, not build outputs: never published.
EXCLUDE = {'barter-raw.json', 'water-areas-raw.json'}

# Group per file name. Order is the order the README lists them in.
GROUPS = {
    'quests': ['catalogue.json', 'catalogue-details-', 'edges-', 'npcs.json'],
    'items': ['items.json', 'item-edges.json', 'item-sets.json', 'item-stats.json',
              'item-variants-'],
    'recipes': ['recipes.json', 'recipe-edges.json'],
    'vendors': ['vendors.json', 'vendor-edges.json'],
    'containers': ['containers.json', 'container-edges.json'],
    'instances': ['instances.json', 'instance-edges.json'],
    'landmarks': ['landmarks.json'],
    'classes': ['classes.json', 'class-enums.json', 'skills.json', 'effects.json',
                'traits.json', 'trait-trees.json', 'races.json', 'professions.json'],
    'world': ['factions.json', 'travel.json', 'stats.json', 'mobs.json',
              'disenchantments.json', 'titles.json', 'virtues.json',
              'milestones.json', 'areas.json', 'water-areas.json'],
    'mounts': ['mounts.json'],
    'tasks': ['tasks.json'],
    'baubles': ['baubles.json'],
    'collections': ['collections.json'],
    'relics': ['relics.json'],
    'birds': ['birds.json'],
    'encounters': ['encounters.json'],
}


def group_of(name):
    for group, prefixes in GROUPS.items():
        for prefix in prefixes:
            if name == prefix or (prefix.endswith('-') and name.startswith(prefix)):
                return group
    return 'other'


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def pack_file(path, target, compresslevel=9):
    """Deterministic gzip: no name, no mtime, the same bytes for the same input."""
    raw = path.read_bytes()
    with target.open('wb') as handle:
        with gzip.GzipFile(filename='', mode='wb', fileobj=handle, mtime=0,
                           compresslevel=compresslevel) as gzip_handle:
            gzip_handle.write(raw)
    return {
        'name': target.name,
        'group': group_of(path.name),
        'size': target.stat().st_size,
        'sha256': sha256_bytes(target.read_bytes()),
        'uncompressed_size': len(raw),
        'uncompressed_sha256': sha256_bytes(raw),
    }


def pack(source, dataset, date, force=False):
    source = Path(source)
    dataset = Path(dataset)
    if not (source / 'manifest.json').is_file():
        raise SystemExit('no manifest in %s; run llb.catalogue.all first' % source)
    # One build per day: a new run replaces the day's build instead of adding
    # a second directory. --force is kept for older builds.
    build_dir = dataset / date
    if build_dir.exists() and not force:
        print('replacing %s (one build per day)' % build_dir)
    build_dir.mkdir(parents=True, exist_ok=True)
    for old in build_dir.glob('*.json.gz'):
        old.unlink()

    rows = []
    for path in sorted(source.glob('*.json')):
        if path.name == 'manifest.json' or path.name in EXCLUDE:
            continue
        rows.append(pack_file(path, build_dir / (path.name + '.gz')))
        print('  %-34s %7.1f MB -> %6.1f MB' % (
            path.name, rows[-1]['uncompressed_size'] / 1048576,
            rows[-1]['size'] / 1048576))

    build = {
        'schema': 1,
        'generator_version': __version__,
        'kind': 'catalogue-build',
        'build': date,
        'generated_utc': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'groups': {group: sorted(row['name'] for row in rows if row['group'] == group)
                   for group in list(GROUPS) + (['other'] if any(
                       row['group'] == 'other' for row in rows) else [])},
        'files': rows,
    }
    (build_dir / 'manifest.json').write_text(
        json.dumps(build, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')

    builds = sorted(path.name for path in dataset.iterdir()
                    if path.is_dir() and (path / 'manifest.json').is_file())
    (dataset / 'manifest.json').write_text(json.dumps({
        'schema': 1, 'kind': 'catalogue-dataset', 'builds': builds,
        'latest': builds[-1] if builds else None,
    }, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    total = sum(row['size'] for row in rows)
    print('packed %d files, %.1f MB -> %s' % (len(rows), total / 1048576, build_dir))
    return build


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path,
                        default=Path.home() / '.cache/llb-catalogue')
    parser.add_argument('--dataset', type=Path, default=DATASET)
    parser.add_argument('--date', default=None,
                        help='build name, default: today (YYYY-MM-DD)')
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    date = args.date or datetime.now().strftime('%Y-%m-%d')
    pack(args.source, args.dataset, date, args.force)
    return 0


if __name__ == '__main__':
    sys.exit(main())
