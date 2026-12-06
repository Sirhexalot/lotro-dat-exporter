"""Instance loot as the table map the site's instance builder reads.

`instance-loots-raw.json` carries the seven lookup tables of the client. Only
the tables a container references are written, exactly as Companion's container
loader only reads those. Each table holds instances; an instance lists its rows
with difficulty tier, group size, level band and trophy list.

    python3 -m lotro_dat_exporter.catalogue.instance_loots \
        --source ../lotro-data/instance-loots-raw.json \
        --containers ../lotro-data/containers.json \
        --output ../lotro-data/instance-loots.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SCHEMA = 1
FIELD_MAP = (
    ('minDifficulty', 'SkirmishMatchParams_DifficultyTier_Min'),
    ('maxDifficulty', 'SkirmishMatchParams_DifficultyTier_Max'),
    ('minGroupSize', 'SkirmishMatchParams_GroupSize_Min'),
    ('maxGroupSize', 'SkirmishMatchParams_GroupSize_Max'),
    ('minLevel', 'SkirmishMatchParams_Level_Min'),
    ('maxLevel', 'SkirmishMatchParams_Level_Max'),
)


def build(source, containers_path, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    containers = json.loads(Path(containers_path).read_text(encoding='utf-8'))
    wanted = {str(entry['customSkirmishLootTableId'])
              for entry in containers['containers'].values()
              if 'customSkirmishLootTableId' in entry}
    entries = raw['entries']
    parameters = raw['parameters']

    tables = []
    for ident in sorted(wanted, key=int):
        table = raw['tables'].get('%08X' % int(ident))
        if table is None:
            continue
        instances = {}
        for entry_id in table['entries']:
            entry = entries.get('%08X' % int(entry_id))
            if not entry:
                continue
            properties = entry.get('properties') or {}
            encounter = properties.get('SkirmishTreasureLookup_EncounterDID')
            trophy = properties.get('SkirmishTreasureLookup_TrophyListTemplateDID')
            if not encounter or not trophy:
                continue
            row = {'trophyListId': trophy}
            parameters_did = properties.get(
                'SkirmishTreasureLookup_SkirmishMatchParametersDID')
            match = (parameters.get('%08X' % int(parameters_did)) or {}
                     ).get('properties') or {}
            for name, property_name in FIELD_MAP:
                value = match.get(property_name)
                if value is not None:
                    row[name] = value
            instances.setdefault(encounter, []).append(row)
        tables.append({
            'id': int(ident),
            'instances': [{'id': encounter, 'loot': rows}
                          for encounter, rows in sorted(instances.items())],
        })

    result = {'schema': SCHEMA, 'kind': 'instance-loots',
              'count': len(tables), 'tables': tables}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    temp.replace(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--source', type=Path, default=data / 'instance-loots-raw.json')
    parser.add_argument('--containers', type=Path, default=data / 'containers.json')
    parser.add_argument('--output', type=Path, default=data / 'instance-loots.json')
    args = parser.parse_args()
    result = build(args.source, args.containers, args.output)
    print('instance loot tables: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
