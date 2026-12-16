"""Build the whole neutral catalogue into one directory.

Every stage keeps its own CLI; this module only runs them in dependency order
and writes the manifest. Nothing is invented here: the inputs are the DAT export
and the neutral files in `lotro-data`, the output is the same JSON the single
stages write.

    python3 -m llb.catalogue.all --output ~/.cache/llb-catalogue
    python3 -m llb.catalogue.all --output /tmp/build --only items,vendors
    python3 -m llb.catalogue.all --output DIR --skip-catalogue
    python3 -m llb.catalogue.all --output DIR --data ../lotro-data --zeigen

The dated inputs (export, NPCs, positions, placed entities, rewards, recipes,
items, vendor stock) are the newest matching directory under `--data`, so a
fresh export needs no edit here. `--export` names the quest/deed export
explicitly; `--zeigen` prints what would be read and stops.

The manifest lists every written file with its size and SHA-256, plus the counts
the files state themselves.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from .. import __version__

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get('MQL_DATA', Path.home() / 'Developer/Lotro/lotro-data'))

# One dated directory per input family is the project's convention; the newest
# name wins. A name sorts by date, so no manifest has to be maintained.
EINGABEN = (
    ('export', 'full-dat-*', 'quests.json', 'catalogue export'),
    ('npcs', 'npcs-[0-9]*', 'raw.jsonl', 'quest-giving NPCs'),
    ('positions', 'did-positions-[0-9]*', 'positions.jsonl', 'object positions'),
    ('placed', 'placed-[0-9]*', 'raw.jsonl', 'placed entities'),
    ('rewards', 'rewards-[0-9]*', 'rewards.json', 'reward export'),
    ('recipes', 'rezepte-[0-9]*', 'recipes.json', 'recipe export'),
    ('items', 'items-[0-9]*', 'items.json', 'item export'),
    ('vendor_items', 'vendor-items-[0-9]*', 'vendor-items.json', 'vendor stock'),
)


def neueste(data, muster, datei, was):
    """The newest dated input directory that actually holds the file."""
    treffer = sorted(p for p in Path(data).glob(muster) if (p / datei).is_file())
    if not treffer:
        raise SystemExit('missing %s: no %s/%s containing %s'
                         % (was, data, muster, datei))
    return treffer[-1]


def eingaben(data=None, export=None):
    """Resolve every dated input once, for the stages that need an explicit path."""
    data = Path(data) if data else DATA
    pfade = {'data': data}
    for schluessel, muster, datei, was in EINGABEN:
        pfade[schluessel] = neueste(data, muster, datei, was)
    if export:
        pfade['export'] = Path(export)
    pfade['inventory'] = pfade['export'] / 'inventory.tsv'
    # Not a dated directory: one barter export is always the current one.
    pfade['barters'] = data / 'barter-raw.json'
    # One raw mission export, like the barter file; rewritten per client patch.
    pfade['missions'] = data / 'missions-raw.json'
    pfade['hobbies'] = data / 'hobbies-raw.json'
    pfade['encounters'] = data / 'encounters-raw.json'
    return pfade


def catalogue_args(pfade):
    data = pfade['data']
    return (
    '--export', str(pfade['export']),
    '--enums', str(data / 'enums/enum-names.json'),
    '--landblocks', str(data / 'landblock-areas.json'),
    '--map-definitions', str(data / 'map-definitions.json'),
    '--moormap', str(data / 'moormap/Defaults.lua'),
    '--npcs', str(pfade['npcs']),
    '--did-positions', str(pfade['positions'] / 'positions.jsonl'),
    '--placed-entities', str(pfade['placed'] / 'raw.jsonl'),
    '--rewards', str(pfade['rewards'] / 'rewards.json'),
    '--classes', str(data / 'classes.json'),
    '--instance-finder', str(data / 'instance-finder.json'),
    '--no-lua',
)

# Order matters: a stage reads what the stages above it wrote. The mob table
# comes first because the catalogue's edge projection checks every creature
# target against `mobs.json`; without it a cold run writes `targets` the
# deliverable cannot resolve.
STAGES = (
    'factions', 'mobs', 'catalogue', 'areas', 'mob-targets', 'effects', 'skills', 'traits', 'classes', 'titles', 'virtues',
    'items', 'item-stats', 'recipes', 'races', 'professions', 'travel', 'stats', 'item-sets', 'vendors',
    'containers', 'instances', 'missions', 'encounters', 'landmarks', 'warbands',
    'disenchantments', 'relics',
    'mounts', 'baubles', 'tasks', 'collections', 'cosmetic-pets', 'hobbies', 'birds',
    'allegiances', 'reputation-modifiers',
    'emotes', 'dungeons', 'housing', 'milestones', 'npcs', 'water-areas',
)


def stage_args(name, output, pfade):
    """The module and its arguments for one stage, writing into `output`."""
    output = Path(output)
    data = pfade['data']
    if name == 'catalogue':
        return ['llb.catalogue', *catalogue_args(pfade), '--catalogue', str(output)]
    if name == 'areas':
        return ['llb.catalogue.areas',
                '--export', str(pfade['export']),
                '--catalogue', str(output / 'catalogue.json'),
                '--output', str(output / 'areas.json')]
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
        return ['llb.catalogue.races', '--source', str(data / 'races-raw.json'),
                '--output', str(output / 'races.json')]
    if name == 'recipes':
        return ['llb.catalogue.recipes',
                '--source', str(pfade['recipes'] / 'recipes.json'),
                '--output', str(output)]
    if name == 'professions':
        return ['llb.catalogue.professions',
                '--source', str(pfade['recipes'] / 'recipes.json'),
                '--client', str(pfade['data'] / 'professions-client.json'),
                '--output', str(output / 'professions.json')]
    if name == 'relics':
        # The relic stage reads the built tables of the stages above it: the
        # stats resolve the mods, effects and classes the targets, and items
        # the names of the sealed items and the refund runes.
        return ['llb.catalogue.relics',
                '--source', str(data / 'relics-raw.json'),
                '--containers', str(data / 'containers-raw.json'),
                '--loot-tables', str(data / 'loot-tables.json'),
                '--items', str(output / 'items.json'),
                '--stats', str(output / 'stats.json'),
                '--progressions', str(data / 'progressions.json'),
                '--effects', str(output / 'effects.json'),
                '--classes', str(output / 'classes.json'),
                '--output', str(output / 'relics.json')]
    if name in ('effects', 'skills', 'factions', 'stats', 'disenchantments',
                'titles'):
        return ['llb.catalogue.%s' % name.replace('-', '_'),
                '--output', str(output / (name + '.json'))]
    if name == 'vendors':
        return ['llb.catalogue.vendors', '--items', str(output / 'items.json'),
                '--vendor-items', str(pfade['vendor_items'] / 'vendor-items.json'),
                '--positions', str(pfade['positions'] / 'positions.jsonl'),
                '--npcs', str(pfade['npcs'] / 'raw.jsonl'),
                '--barter-export', str(pfade['barters']),
                '--output', str(output)]
    if name == 'containers':
        return ['llb.catalogue.containers', '--items', str(output / 'items.json'),
                '--classes', str(output / 'classes.json'), '--output', str(output)]
    if name == 'instances':
        return ['llb.catalogue.instances',
                '--source', str(data / 'instance-finder.json'),
                '--output', str(output)]
    if name == 'missions':
        return ['llb.catalogue.missions',
                '--source', str(pfade['missions']),
                '--export', str(pfade['export']),
                '--catalogue', str(output / 'catalogue.json'),
                '--items', str(output / 'items.json'),
                '--factions', str(output / 'factions.json'),
                '--output', str(output / 'missions.json')]
    if name == 'encounters':
        return ['llb.catalogue.encounters',
                '--source', str(pfade['encounters']),
                '--catalogue', str(output / 'catalogue.json'),
                '--output', str(output / 'encounters.json')]
    if name == 'warbands':
        return ['llb.catalogue.warbands',
                '--export', str(pfade['export']),
                '--catalogue', str(output / 'catalogue.json'),
                '--mobs', str(output / 'mobs.json'),
                '--rewards', str(pfade['rewards'] / 'rewards.json'),
                '--items', str(output / 'items.json'),
                '--factions', str(output / 'factions.json'),
                '--output', str(output / 'warbands.json')]
    if name == 'landmarks':
        return ['llb.catalogue.landmarks', '--output', str(output)]
    if name == 'travel':
        return ['llb.catalogue.travel', '--source', str(data / 'travel-raw.json'),
                '--factions', str(output / 'factions.json'),
                '--positions', str(pfade['positions'] / 'positions.jsonl'),
                '--output', str(output / 'travel.json')]
    if name == 'items':
        return ['llb.catalogue.items', '--source', str(pfade['items'] / 'items.json'),
                '--enums', str(data / 'enums/enum-names.json'),
                '--output', str(output)]
    if name == 'item-stats':
        # One export file in the data root, not a dated directory. The module
        # names the file itself, so --output is the catalogue directory.
        return ['llb.catalogue.item_stats',
                '--source', str(data / 'item-stats.json'),
                '--output', str(output)]
    if name == 'landmarks':
        return ['llb.catalogue.landmarks', '--export', str(pfade['export']),
                '--positions', str(pfade['positions'] / 'positions.jsonl'),
                '--output', str(output)]
    if name == 'virtues':
        return ['llb.catalogue.virtues', '--source', str(pfade['rewards'] / 'rewards.json'),
                '--traits', str(output / 'traits.json'),
                '--output', str(output)]
    if name == 'mounts':
        return ['llb.catalogue.mounts', '--source', str(data / 'mounts-raw.json'),
                '--output', str(output / 'mounts.json')]
    if name == 'baubles':
        return ['llb.catalogue.baubles', '--source', str(data / 'baubles-raw.json'),
                '--output', str(output / 'baubles.json')]
    if name == 'collections':
        return ['llb.catalogue.collections', '--source', str(data / 'collections-raw.json'),
                '--titles', str(data / 'titles-raw.json'),
                '--output', str(output / 'collections.json')]
    if name == 'allegiances':
        return ['llb.catalogue.allegiances', '--source', str(data / 'allegiances-raw.json'),
                '--catalogue', str(output / 'catalogue.json'),
                '--skills', str(output / 'skills.json'),
                '--enums', str(data / 'enums/enum-names.json'),
                '--output', str(output / 'allegiances.json')]
    if name == 'reputation-modifiers':
        return ['llb.catalogue.reputation_modifiers',
                '--source', str(data / 'reputation-modifiers-raw.json'),
                '--output', str(output / 'reputation-modifiers.json')]
    if name == 'mob-targets':
        return ['llb.catalogue.mob_targets',
                '--mobs', str(output / 'mobs.json'),
                '--edges', str(output / 'edges-en.json'),
                '--output', str(output / 'mobs.json')]
    if name == 'mobs':
        return ['llb.catalogue.mobs', '--source', str(data / 'mobs-raw.json'),
                '--loot', str(data / 'loot-tables.json'),
                '--positions', str(pfade['positions'] / 'positions.jsonl'),
                '--landblocks', str(data / 'landblock-areas.json'),
                '--enums', str(data / 'enums/enum-names.json'),
                '--factions', str(output / 'factions.json'),
                '--geo-areas', str(data / 'geo-areas.json'),
                '--output', str(output / 'mobs.json')]
    if name == 'emotes':
        return ['llb.catalogue.emotes', '--source', str(data / 'emotes-raw.json'),
                '--output', str(output / 'emotes.json')]
    if name == 'dungeons':
        return ['llb.catalogue.dungeons', '--source', str(data / 'dungeons-raw.json'),
                '--traits', str(output / 'traits.json'),
                '--output', str(output / 'dungeons.json')]
    if name == 'housing':
        return ['llb.catalogue.housing', '--source', str(data / 'housing-raw.json'),
                '--enums', str(data / 'enums/enum-names.json'),
                '--traits', str(output / 'traits.json'),
                '--output', str(output / 'housing.json')]
    if name == 'water-areas':
        return ['llb.catalogue.water_areas', '--source', str(pfade['water_areas']),
                '--output', str(output / 'water-areas.json')]
    if name == 'cosmetic-pets':
        return ['llb.catalogue.cosmetic_pets',
                '--source', str(data / 'cosmetic-pets-raw.json'),
                '--collections', str(output / 'collections.json'),
                '--enums', str(data / 'enums/enum-names.json'),
                '--output', str(output / 'cosmetic-pets.json')]
    if name == 'hobbies':
        return ['llb.catalogue.hobbies', '--source', str(data / 'hobbies-raw.json'),
                '--items', str(output / 'items.json'),
                '--catalogue', str(output / 'catalogue.json'),
                '--output', str(output / 'hobbies.json')]
    if name == 'birds':
        return ['llb.catalogue.birds',
                '--source', str(pfade['hobbies']),
                '--items', str(output / 'items.json'),
                '--hobbies', str(output / 'hobbies.json'),
                '--catalogue', str(output / 'catalogue.json'),
                '--enums', str(data / 'enums/enum-names.json'),
                '--output', str(output / 'birds.json')]
    if name == 'milestones':
        return ['llb.catalogue.milestones', '--source', str(data / 'milestones-raw.json'),
                '--positions', str(pfade['positions'] / 'positions.jsonl'),
                '--landblocks', str(data / 'landblock-areas.json'),
                '--output', str(output / 'milestones.json')]
    if name == 'npcs':
        return ['llb.catalogue.npcs', '--source', str(data / 'npcs-raw.json'),
                '--positions', str(pfade['positions'] / 'positions.jsonl'),
                '--landblocks', str(data / 'landblock-areas.json'),
                '--givers', str(data / 'quest-giver-names.json'),
                '--classes', str(output / 'classes.json'),
                '--output', str(output / 'npcs.json')]
    if name == 'tasks':
        return ['llb.catalogue.tasks',
                '--export', str(pfade['export']),
                '--items', str(output / 'items.json'),
                '--factions', str(output / 'factions.json'),
                '--output', str(output / 'tasks.json')]
    return ['llb.catalogue.%s' % name.replace('-', '_'), '--output', str(output)]


def run(name, output, pfade):
    """Run one stage in the repository, so its relative inputs resolve."""
    command = [sys.executable, '-m', *stage_args(name, output, pfade)]
    result = subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True)
    if result.returncode:
        sys.stderr.write(result.stdout)
        sys.stderr.write(result.stderr)
        raise SystemExit('stage %s failed' % name)
    return name


DATUM = re.compile(r'(\d{4}-\d{2}-\d{2})')


def datumsstand(pfade):
    """The date of the newest client export the catalogue was built from.

    Every input is a dated directory, so the catalogue knows how old its data
    is without anyone typing a date. The website shows it as "data as of".
    """
    datiert = []
    for schluessel, wert in pfade.items():
        if schluessel == 'data':
            continue
        treffer = DATUM.search(Path(wert).name)
        if treffer:
            datiert.append((treffer.group(1), schluessel))
    if not datiert:
        return {}
    newest = max(datum for datum, _ in datiert)
    return {'data_date': newest,
            'data_inputs': {name: Path(pfade[name]).name
                            for datum, name in datiert if datum == newest}}


def manifest(output, stages, pfade=None):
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
    if pfade:
        payload.update(datumsstand(pfade))
    (output / 'manifest.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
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
    parser.add_argument('--data', type=Path, default=None,
                        help='root of the dated inputs (default %s or MQL_DATA)' % DATA)
    parser.add_argument('--export', type=Path, default=None,
                        help='quest/deed export explicitly (default: newest full-dat-*)')
    parser.add_argument('--water-areas-source', type=Path,
                        help='reviewed water export (default: water-areas-raw.json in the data root, if present)')
    parser.add_argument('--zeigen', action='store_true',
                        help='print the resolved inputs and stop')
    args = parser.parse_args()
    output = args.output
    if args.check:
        return check(output)
    pfade = eingaben(args.data, args.export)
    water_source = args.water_areas_source or pfade['data'] / 'water-areas-raw.json'
    if water_source.is_file():
        pfade['water_areas'] = water_source
    elif (args.water_areas_source or 'water-areas' in args.only.split(',')
          or (not args.only and (output / 'water-areas.json').exists())):
        raise SystemExit(f'missing reviewed water export: {water_source}')
    if args.zeigen:
        for schluessel, wert in sorted(pfade.items()):
            print('%-12s %s' % (schluessel, wert))
        return 0
    if 'vendors' in args.only.split(',') or not args.only:
        if not Path(pfade['barters']).is_file():
            raise SystemExit('missing barter export: %s (exporters/export_barter.py)'
                             % pfade['barters'])
    output.mkdir(parents=True, exist_ok=True)
    stages = [stage for stage in STAGES
              if (not args.only or stage in args.only.split(','))
              and (stage != 'water-areas' or 'water_areas' in pfade)
              and not (args.skip_catalogue and stage == 'catalogue')]
    for name in stages:
        print('== %s' % name, flush=True)
        run(name, output, pfade)
    payload = manifest(output, stages, pfade)
    print('manifest: %d files -> %s' % (len(payload['files']), output / 'manifest.json'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
