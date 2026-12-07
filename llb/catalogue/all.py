"""Build the whole neutral catalogue into one directory.

Every stage keeps its own CLI; this module only runs them in dependency order
and writes the manifest. Nothing is invented here: the inputs are the DAT export
and the neutral files in `lotro-data`, the output is the same JSON the single
stages write.

    python3 -m llb.catalogue.all --output ~/.cache/llb-catalogue
    python3 -m llb.catalogue.all --output /tmp/build --only items,vendors
    python3 -m llb.catalogue.all --output DIR --skip-catalogue

The manifest lists every written file with its size and SHA-256, plus the counts
the files state themselves.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from .. import __version__

ROOT = Path(__file__).resolve().parents[2]
DATA = Path.home() / 'Developer/Lotro/lotro-data'
EXPORT = DATA / 'full-dat-en-de-fr-2026-11-03'

CATALOGUE_ARGS = (
    '--export', str(EXPORT),
    '--enums', str(DATA / 'enums/enum-names.json'),
    '--landblocks', str(DATA / 'landblock-areas.json'),
    '--map-definitions', str(DATA / 'map-definitions.json'),
    '--moormap', str(DATA / 'moormap/Defaults.lua'),
    '--npcs', str(DATA / 'npcs-2026-11-03'),
    '--did-positions', str(DATA / 'did-positions-2026-11-03/positions.jsonl'),
    '--placed-entities', str(DATA / 'placed-2026-11-03/raw.jsonl'),
    '--rewards', str(DATA / 'rewards-2026-12-07/rewards.json'),
    '--no-lua',
)

# Order matters: a stage reads what the stages above it wrote.
STAGES = (
    'catalogue', 'effects', 'skills', 'traits', 'classes', 'titles', 'virtues',
    'items', 'recipes', 'factions', 'races', 'professions', 'travel', 'stats', 'item-sets', 'vendors',
    'containers', 'instances', 'landmarks', 'mobs', 'disenchantments',
)


def stage_args(name, output):
    """The module and its arguments for one stage, writing into `output`."""
    output = Path(output)
    if name == 'catalogue':
        return ['llb.catalogue', *CATALOGUE_ARGS, '--catalogue', str(output)]
    if name == 'traits':
        return ['llb.catalogue.traits',
                '--skills', str(output / 'skills.json'),
                '--effects', str(output / 'effects.json'),
                '--traits', str(output / 'traits.json'),
                '--trees', str(output / 'trait-trees.json')]
    if name == 'classes':
        return ['llb.catalogue.classes',
                '--skills', str(output / 'skills.json'),
                '--output', str(output / 'classes.json')]
    if name == 'item-sets':
        return ['llb.catalogue.item_sets', '--output', str(output / 'item-sets.json')]
    if name == 'races':
        return ['llb.catalogue.races', '--source', str(DATA / 'races-raw.json'),
                '--output', str(output / 'races.json')]
    if name == 'professions':
        return ['llb.catalogue.professions',
                '--source', str(DATA / 'rezepte-2026-12-06/recipes.json'),
                '--client', str(DATA / 'professions-client.json'),
                '--output', str(output / 'professions.json')]
    if name in ('effects', 'skills', 'factions', 'stats', 'mobs', 'disenchantments',
                'titles'):
        return ['llb.catalogue.%s' % name.replace('-', '_'),
                '--output', str(output / (name + '.json'))]
    if name == 'vendors':
        return ['llb.catalogue.vendors', '--items', str(output / 'items.json'),
                '--output', str(output)]
    if name == 'containers':
        return ['llb.catalogue.containers', '--items', str(output / 'items.json'),
                '--classes', str(output / 'classes.json'), '--output', str(output)]
    if name == 'instances':
        return ['llb.catalogue.instances',
                '--source', str(DATA / 'instance-finder.json'),
                '--output', str(output)]
    if name == 'landmarks':
        return ['llb.catalogue.landmarks', '--output', str(output)]
    if name == 'travel':
        return ['llb.catalogue.travel', '--factions', str(output / 'factions.json'),
                '--output', str(output / 'travel.json')]
    return ['llb.catalogue.%s' % name.replace('-', '_'), '--output', str(output)]


def run(name, output):
    """Run one stage in the repository, so its relative inputs resolve."""
    command = [sys.executable, '-m', *stage_args(name, output)]
    result = subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True)
    if result.returncode:
        sys.stderr.write(result.stdout)
        sys.stderr.write(result.stderr)
        raise SystemExit('stage %s failed' % name)
    return name


def manifest(output, stages):
    """Files, sizes and hashes, plus the counts the files state themselves."""
    output = Path(output)
    rows = []
    for path in sorted(output.glob('*.json')):
        if path.name == 'manifest.json':
            continue
        data = None
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (UnicodeDecodeError, json.JSONDecodeError):
            data = None
        rows.append({
            'name': path.name,
            'size': path.stat().st_size,
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'kind': (data or {}).get('kind') if isinstance(data, dict) else None,
            'count': (data or {}).get('count') if isinstance(data, dict) else None,
        })
    payload = {'schema': 1, 'generator_version': __version__, 'kind': 'manifest', 'stages': list(stages),
               'files': rows}
    (output / 'manifest.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return payload


def check(output):
    """Compare a directory against its manifest: sizes, hashes, extra files."""
    output = Path(output)
    path = output / 'manifest.json'
    if not path.is_file():
        raise SystemExit('no manifest: %s' % path)
    payload = json.loads(path.read_text(encoding='utf-8'))
    problems = []
    named = set()
    for row in payload.get('files') or []:
        named.add(row['name'])
        file = output / row['name']
        if not file.is_file():
            problems.append('%s: missing' % row['name'])
            continue
        if file.stat().st_size != row['size']:
            problems.append('%s: size %d != %d' % (row['name'], file.stat().st_size,
                                                   row['size']))
            continue
        if hashlib.sha256(file.read_bytes()).hexdigest() != row['sha256']:
            problems.append('%s: sha256 mismatch' % row['name'])
    for file in sorted(output.glob('*.json')):
        if file.name not in named and file.name != 'manifest.json':
            problems.append('%s: not in the manifest' % file.name)
    for problem in problems:
        print('PROBLEM %s' % problem)
    if problems:
        return 1
    print('ok: %d files, every hash and size matches' % len(named))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output', type=Path,
                        default=Path.home() / '.cache/llb-catalogue')
    parser.add_argument('--only', default='', help='comma-separated stage names')
    parser.add_argument('--skip-catalogue', action='store_true')
    parser.add_argument('--check', action='store_true',
                        help='compare the directory against its manifest')
    args = parser.parse_args()
    output = args.output
    if args.check:
        return check(output)
    output.mkdir(parents=True, exist_ok=True)
    stages = [stage for stage in STAGES
              if (not args.only or stage in args.only.split(','))
              and not (args.skip_catalogue and stage == 'catalogue')]
    for name in stages:
        print('== %s' % name, flush=True)
        run(name, output)
    payload = manifest(output, stages)
    print('manifest: %d files -> %s' % (len(payload['files']), output / 'manifest.json'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
