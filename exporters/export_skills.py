"""Stage 1 for skills: the client's skill records.

Skills are the class 827 records from the client inventory. The skill category
enum (`SkillCharacteristicCategory`) is added to the enum export.

    python3 exporters/export_skills.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ../lotro-data/skills-raw.json
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

SKILL_CLASS = 827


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
            if len(parts) >= 2 and int(parts[1]) == SKILL_CLASS:
                ids.append(parts[0].upper())
    ids.sort()
    if not ids:
        raise SystemExit('no skills in %s' % args.inventory)
    records, errors = read_records(args.client, args.languages.split(','), ids)
    # Inventory ids without a properties block are not skills (the client's own
    # loader skips them as well).
    missing = sorted(error['id'] for error in errors)
    result = {'schema': 1, 'kind': 'skills-raw', 'count': len(records),
              'missing': missing, 'skills': records}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('skills: %d -> %s (%d ids without records)'
          % (len(records), args.output, len(missing)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
