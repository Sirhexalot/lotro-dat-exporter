"""Names of the effects that skills apply.

`skills.json` names every effect a skill applies. This reads those effect
records (class 737) and keeps the localized `Effect_Name` — for travel skills
that is where "Hunter Travel to Thorin's Hall" comes from.

    python3 exporters/export_skill_effects.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --skills ../lotro-data/skills.json \
        --output ../lotro-data/skill-effects.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

EFFECT_CLASS = 737


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--skills', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()
    skills = json.loads(args.skills.read_text(encoding='utf-8'))['skills']
    ids = sorted({effect for skill in skills for effect in skill.get('effects') or []})
    if not ids:
        raise SystemExit('no effects in %s' % args.skills)
    records, errors = read_records(args.client, args.languages.split(','),
                                   ['%08X' % value for value in ids])
    if errors:
        raise SystemExit('DAT read failed: %s' % errors[0])
    effects = {}
    for ident, row in records.items():
        properties = row.get('properties') or {}
        name = properties.get('Effect_Name')
        if not isinstance(name, dict):
            continue
        effects[ident] = {'id': int(ident, 16), 'name': name.get('texts') or {},
                          'class': row.get('class_index')}
    result = {'schema': 1, 'kind': 'skill-effects', 'count': len(effects),
              'effects': effects}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('skill effects: %d -> %s' % (len(effects), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
