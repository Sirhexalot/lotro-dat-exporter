"""Stage 2 for item sets: definitions from the client's set records.

Reads the raw dump of `export_item_sets.py` and writes a neutral `item-sets.json`.
The filters match LOTRO Companion's loader: names containing "TBD" and PVP sets
(`Set_TraitSet_Class` 213) are dropped. Bonus stats are resolved through the
neutral `stats.json` (property id -> legacy key).

    python3 -m lotro_dat_exporter.catalogue.item_sets \
        --source ../lotro-data/sets-raw.jsonl --stats ../lotro-data/stats.json \
        --output ../lotro-data/item-sets.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
PVP_CLASS = 213


def texts(value):
    if isinstance(value, dict) and 'texts' in value:
        raw = value.get('texts') or {}
        return {lang: (raw.get(lang) or raw.get('en') or '').replace('\\n', '\n') or None
                for lang in LANGUAGES}
    return {lang: None for lang in LANGUAGES}


def build(source, stats_path, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    stats = json.loads(Path(stats_path).read_text(encoding='utf-8'))['stats']
    stat_key = {str(entry['id']): entry.get('legacy_key') or entry['key']
                for entry in stats}
    sets = []
    for ident, row in raw['sets'].items():
        props = row.get('properties') or {}
        name = texts(props.get('Set_Name'))
        if not any(name.values()) or 'TBD' in (name.get('en') or ''):
            continue
        if props.get('Set_TraitSet_Class') == PVP_CLASS:
            continue
        bonuses = []
        for bonus in props.get('Set_ActiveCountDataList') or []:
            mods = []
            for mod in bonus.get('Mod_Array') or []:
                modified = mod.get('Mod_Modified')
                progression = mod.get('Mod_Progression')
                if str(modified) not in stat_key or not progression:
                    continue
                mods.append({'stat': stat_key[str(modified)],
                             'operation': mod.get('Mod_Op'),
                             'progression': '%08X' % int(progression)})
            scripts = bonus.get('Set_StartScriptID')
            if isinstance(scripts, int):
                scripts = [scripts]
            bonuses.append({'count': bonus.get('Set_ActiveCount'),
                            'mods': mods,
                            'scripts': [('%08X' % int(value)) for value in scripts or []]})
        sets.append({
            'id': ident,
            'name': name,
            'level': props.get('Set_Level') if (props.get('Set_Level') or 0) >= 0 else None,
            'required_level': props.get('Set_LevelRequired'),
            'max_level': props.get('Set_MaxPlayerLevel'),
            'use_average_item_level': props.get('ItemGameSet_UseAverageItemLevelForSetLevel') == 1,
            'description': texts(props.get('Set_Description')),
            'icon': props.get('Set_Icon'),
            'members': ['%08X' % int(value) for value in props.get('Set_MemberList') or []],
            'bonuses': bonuses,
            'trait_set_class': props.get('Set_TraitSet_Class'),
        })
    sets.sort(key=lambda entry: entry['id'])
    result = {'schema': SCHEMA, 'kind': 'item-sets', 'count': len(sets), 'sets': sets}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    temp.replace(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/sets-raw.jsonl')
    parser.add_argument('--stats', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/stats.json')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/item-sets.json')
    args = parser.parse_args()
    result = build(args.source, args.stats, args.output)
    print('item sets: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
