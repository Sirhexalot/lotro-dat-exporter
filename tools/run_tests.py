#!/usr/bin/env python3
"""Run the exporter tests in a fast lane or the full lane.

The heavy tests open the client DAT archives or LOTRO Companion files; one of
them streams four million map markers. They are the verification for a release,
not something every commit needs.

    python3 tools/run_tests.py            # fast: no client, no Companion
    python3 tools/run_tests.py --all      # everything, including the client runs
    python3 tools/run_tests.py --list     # which lane a module runs in

A module counts as heavy when it imports the DAT reader (`DatSource`,
`read_records`), references the Companion directory or spawns a subprocess.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / 'tests'

HEAVY = {
    'test_class_stats', 'test_classes', 'test_containers', 'test_dat_inventory',
    'test_dat_properties', 'test_deed_requirements', 'test_disenchantments',
    'test_effects', 'test_enums', 'test_export_python', 'test_factions',
    'test_geo_areas', 'test_heightmap', 'test_instance_loots',
    'test_item_export_neutral', 'test_item_icons', 'test_item_meta',
    'test_item_sets', 'test_item_stats', 'test_landblocks', 'test_loot',
    'test_map_definitions', 'test_map_images', 'test_map_markers', 'test_mobs',
    'test_baubles', 'test_collections', 'test_milestones_client', 'test_mounts',
    'test_npcs_client', 'test_progressions',
    'test_python_backend', 'test_quest_givers',
    'test_resource_markers', 'test_skill_effects', 'test_skills', 'test_stats',
    'test_tasks', 'test_titles', 'test_traits', 'test_travel', 'test_wstate',
}


def modules():
    return sorted(path.stem for path in TESTS.glob('test_*.py'))


def lane(name, full):
    return 'all' if full or name in HEAVY else 'fast'


def run(names):
    failures = []
    started = time.time()
    for name in names:
        begin = time.time()
        result = subprocess.run(
            [sys.executable, '-m', 'unittest', '-q', 'tests.%s' % name],
            cwd=str(ROOT), capture_output=True, text=True)
        took = time.time() - begin
        state = 'ok' if result.returncode == 0 else 'FAIL'
        print('%-28s %-5s %6.1f s' % (name, state, took), flush=True)
        if result.returncode:
            failures.append(name)
            sys.stderr.write(result.stderr[-2000:])
    print('\n%d modules in %.1f s, %d failed' % (len(names), time.time() - started,
                                                 len(failures)))
    return 1 if failures else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--all', action='store_true', help='include the client runs')
    parser.add_argument('--list', action='store_true', help='show the lanes')
    args = parser.parse_args()
    names = modules()
    if args.list:
        for name in names:
            print('%-28s %s' % (name, lane(name, args.all)))
        return 0
    selected = [name for name in names if lane(name, args.all) != 'all' or args.all]
    return run(selected)


if __name__ == '__main__':
    raise SystemExit(main())
