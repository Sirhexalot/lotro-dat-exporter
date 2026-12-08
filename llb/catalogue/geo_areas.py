"""Geographic areas: region -> territory -> area, plus the client's rooms.

The client stores the hierarchy in its area records: regions (class 180) carry
`Area_RegionID`, territories (692) name their region in `Area_Region`, areas
(690) name their territory in `Area_Territory`, and rooms/dungeons (691) carry
`Dungeon_Name` and `Dungeon_MapData` (the basemap).

    python3 -m llb.catalogue.geo_areas \
        --source ../full-dat-en-de-fr-2026-11-03/areas.json \
        --output ../lotro-data/geo-areas.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
REGION_CLASS = 180
AREA_CLASS = 690
DUNGEON_CLASS = 691
TERRITORY_CLASS = 692


def names(value):
    if not isinstance(value, dict):
        return {lang: None for lang in LANGUAGES}
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    default = value.get('value')
    return {lang: ((texts.get(lang) or default or '').replace('\\n', '\n')
                   .strip() or None)
            for lang in LANGUAGES}


def build(source, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    regions, territories, areas, dungeons = {}, {}, {}, {}
    for record in raw:
        ident = int(record['id'], 16)
        properties = record.get('properties') or {}
        name = names(record.get('title'))
        cls = record.get('class_index')
        if cls == REGION_CLASS:
            regions[str(ident)] = {'id': ident, 'name': name,
                                   'number': properties.get('Area_RegionID')}
        elif cls == TERRITORY_CLASS:
            territories[str(ident)] = {
                'id': ident, 'name': name,
                'region': properties.get('Area_Region')}
        elif cls == AREA_CLASS:
            areas[str(ident)] = {
                'id': ident, 'name': name,
                'territory': properties.get('Area_Territory'),
                'icon': properties.get('Area_Icon')}
        elif cls == DUNGEON_CLASS:
            dungeons[str(ident)] = {
                'id': ident, 'name': name,
                'basemap': properties.get('Dungeon_MapData'),
                'parent': properties.get('Dungeon_ParentDungeon')}
    result = {'schema': SCHEMA, 'kind': 'geo-areas',
              'counts': {'regions': len(regions), 'territories': len(territories),
                         'areas': len(areas), 'dungeons': len(dungeons)},
              'regions': regions, 'territories': territories,
              'areas': areas, 'dungeons': dungeons}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--source', type=Path,
                        default=data / 'full-dat-en-de-fr-2026-11-03/areas.json')
    parser.add_argument('--output', type=Path, default=data / 'geo-areas.json')
    args = parser.parse_args()
    result = build(args.source, args.output)
    print('geo areas: %s -> %s' % (result['counts'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
