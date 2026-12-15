"""Client geography and the completeness mapping into the catalogue's area tree.

The client stores its own four-level geography: five regions (class 180), 86
territories (692, 82 distinct names) and 679 areas (690). Several areas share a
name (52 names, 73 extra rows), two territories are both called "Angmar", and
some rows are developer test or placeholder records.

The catalogue keeps its own visible order: eight regions and 78 zones (the
"Bundesländer"), which match 78 of the client territory names exactly. Every
playable client area is placed under the zone named by its client territory.
Client areas named exactly like their own zone are merged into the zone node
instead of duplicating the name, and duplicate rows (same zone and English
name) merge into one node with `client_ids` keeping every client id. Client
territories without one of our zones (Seamia, Hithaeglir, Unassigned and the
empty Rohan - Wildermore) contain only hidden test/placeholder rows; they stay
explicitly hidden in `areas.json`.

Hidden rules (name based, because the client carries no hidden flag):

* ``test`` - Test, Mount Test Area, Skirmish-ville / Scharmützel-Fertigkeiten:,
  Eyes and Guard Tavern, Seamia East / West;
* ``placeholder`` - Unexplored Territory / Unerforschtes Gebiet, NAME_ME - ...,
  TBD - ..., the shadows... / die Schatten ...

    python3 -m llb.catalogue.areas \\
        --export ../lotro-data/full-dat-en-de-fr-2026-12-09 \\
        --catalogue ~/.cache/llb-catalogue/catalogue.json \\
        --output ~/.cache/llb-catalogue/areas.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
REGION_CLASS = 180
TERRITORY_CLASS = 692
AREA_CLASS = 690

TEST_NAMES = {
    'Test', 'Mount Test Area', 'Skirmish-ville', 'Scharmützel-Fertigkeiten:',
    'Eyes and Guard Tavern', 'Seamia East', 'Seamia West',
}
PLACEHOLDER_PATTERN = re.compile(
    r'^(Unexplored Territory|Unerforschtes Gebiet|NAME_ME|TBD|'
    r'the shadows\.\.\.|die Schatten \.\.\.)', re.I)

# Legacy area-tree keys of the 2026-12-15 build that were not client faithful:
# 13 old multiple assignments / category-only placements plus two spelling
# variants that duplicate a real client name. They are removed from area_tree
# and resolved through `area_aliases` in catalogue.json.
LEGACY_AREA_ALIASES = {
    'area:Central Gondor:Dor-en-Ernil': 'area:Belfalas & Dor-en-Ernil:Dor-en-Ernil',
    'area:Central Gondor:Lower Lebennin': 'area:Lebennin:Lower Lebennin',
    'area:Eastern Gondor:Upper Lebennin': 'area:Lebennin:Upper Lebennin',
    'area:Far Anórien:Beacon Hills': 'area:Anórien:Beacon Hills',
    'area:Far Anórien:Taur Drúadan': 'area:Anórien:Taur Drúadan',
    "area:King's Gondor:Blackroot Vale":
        "area:Western Gondor:Blackroot Vale (King's Gondor)",
    "area:King's Gondor:Dor-en-Ernil":
        "area:Belfalas & Dor-en-Ernil:Dor-en-Ernil (King's Gondor)",
    "area:King's Gondor:Lamedon":
        "area:Western Gondor:Lamedon (King's Gondor)",
    "area:King's Gondor:Lower Lebennin":
        "area:Lebennin:Lower Lebennin (King's Gondor)",
    "area:King's Gondor:The Havens of Belfalas":
        "area:Belfalas & Dor-en-Ernil:The Havens of Belfalas (King's Gondor)",
    "area:King's Gondor:Upper Lebennin":
        "area:Lebennin:Upper Lebennin (King's Gondor)",
    'area:Old Anórien:Talath Anor': 'area:Anórien:Talath Anor',
    'area:Wildermore:Balewood': 'area:Fangorn:Balewood',
    'area:Wildermore:Fallows': 'area:Wildermore:The Fallows',
    'area:The Vales of Anduin:Beorning-lands':
        'area:The Vales of Anduin:Beorninglands',
    'area:Imlad Morgul:Rath Dúath': 'area:Imlad Morgul:Rath Duath',
    'area:Umbar-môkh:Dil-irmíz, the Berths':
        'area:Umbar-môkh:Dil-irmíz, The Berths',
    'area:Umbar-môkh:Ilmabiri, the Wells':
        'area:Umbar-môkh:Ilmabiri, The Wells',
    'area:Umbar-môkh:Kamrabezûr, the Vaults':
        'area:Umbar-môkh:Kamrabezûr, The Vaults',
    'area:Umbar-môkh:Khabârkhad, the Crypts':
        'area:Umbar-môkh:Khabârkhad, The Crypts',
    'area:Umbar-môkh:Tâkhdar, the Cellars':
        'area:Umbar-môkh:Tâkhdar, The Cellars',
}

# Spellings used by old category labels that differ from the client's English
# area name. Keyed by the folded spelling (case and accents folded only, so
# "After Battle" and "After-battle" stay distinct).
AREA_NAME_ALIASES = {
    'fallows': 'The Fallows',
    'beorning-lands': 'Beorninglands',
}


def fold(text: str) -> str:
    text = str(text or '').lower()
    for source, target in (('á','a'),('à','a'),('â','a'),('ä','a'),('ã','a'),('å','a'),
                           ('é','e'),('è','e'),('ê','e'),('ë','e'),
                           ('í','i'),('ì','i'),('î','i'),('ï','i'),
                           ('ó','o'),('ò','o'),('ô','o'),('ö','o'),('õ','o'),
                           ('ú','u'),('ù','u'),('û','u'),('ü','u'),
                           ('ç','c'),('ñ','n'),('ß','ss')):
        text = text.replace(source, target)
    return text.strip()


def names(record) -> dict:
    """The localized `Area_Name` (fallback title) with trimmed single lines."""
    props = record.get('properties') or {}
    value = props.get('Area_Name') or record.get('title') or {}
    texts = value.get('texts') if isinstance(value, dict) else None
    texts = texts if isinstance(texts, dict) else {}
    default = value.get('value') if isinstance(value, dict) else None
    result = {}
    for language in LANGUAGES:
        raw = texts.get(language) or default or ''
        text = str(raw).replace('\\n', '\n').strip()
        result[language] = text or None
    if not result.get('en'):
        result['en'] = result.get('de') or result.get('fr') or ''
    for language in LANGUAGES:
        if not result.get(language):
            result[language] = result['en']
    return result


def ident(value) -> str | None:
    if value is None:
        return None
    try:
        return '%08X' % (int(value) & 0xffffffff)
    except (TypeError, ValueError):
        return None


def hidden_reason_for(name: dict) -> str | None:
    en = (name.get('en') or '').strip()
    de = (name.get('de') or '').strip()
    if en in TEST_NAMES or de in TEST_NAMES:
        return 'test'
    if PLACEHOLDER_PATTERN.match(en) or PLACEHOLDER_PATTERN.match(de):
        return 'placeholder'
    return None


def build_model(raw_records, zone_keys):
    """Normalise the client rows and map them onto our zone/area tree.

    ``zone_keys`` is the set of our zone keys (``zone:Bree-land`` ...). All 78
    match a client territory's English name; the remaining four territories
    carry no zone.
    """
    zone_keys = set(zone_keys)
    regions, territories, raw_areas = {}, {}, {}
    for record in raw_records:
        cls = record.get('class_index')
        rid = str(record.get('id') or '').upper()
        props = record.get('properties') or {}
        if cls == REGION_CLASS:
            regions[rid] = {
                'id': rid,
                'number': props.get('Area_RegionID'),
                'name': names(record),
            }
        elif cls == TERRITORY_CLASS:
            region = ident(props.get('Area_Region'))
            territories[rid] = {
                'id': rid,
                'region': region,
                'name': names(record),
                'zone': None,
            }
        elif cls == AREA_CLASS:
            raw_areas[rid] = {
                'id': rid,
                'territory': ident(props.get('Area_Territory')),
                'name': names(record),
                'icon': props.get('Area_Icon') if isinstance(props.get('Area_Icon'), int) else None,
            }

    # A territory carries one of our zones only when it has at least one
    # visible area and its name is one of the active zones. Hithaeglir has only
    # placeholder rows and Rohan - Wildermore is empty; neither adds a zone.
    territory_visible = set()
    for area in raw_areas.values():
        if hidden_reason_for(area['name']) is None:
            territory_visible.add(area['territory'])
    territory_zone = {}
    for tid, territory in territories.items():
        zone_key = 'zone:' + (territory['name'].get('en') or '')
        scope = (zone_key if zone_key in zone_keys and tid in territory_visible
                 else None)
        territory['zone'] = scope
        territory_zone[tid] = scope

    rows = {}
    groups = defaultdict(list)
    for aid, area in sorted(raw_areas.items(), key=lambda item: int(item[0], 16)):
        territory = territories.get(area['territory']) or {}
        zone_key = territory_zone.get(area['territory'])
        region_id = territory.get('region')
        reason = hidden_reason_for(area['name'])
        english = (area['name'].get('en') or '').strip()
        row = {
            'id': aid,
            'name': area['name'],
            'territory': area['territory'],
            'region': region_id,
            'icon': area['icon'],
            'zone': zone_key,
        }
        if reason:
            row['hidden'] = True
            row['hidden_reason'] = reason
            row['status'] = 'hidden'
            row['tree_key'] = None
            if zone_key:
                key = 'area:%s:%s' % (zone_key[5:], english)
                row['tree_key'] = key
                groups[('hidden', zone_key, english, reason)].append(row)
            rows[aid] = row
        elif zone_key:
            row['status'] = 'assigned'
            row['hidden'] = False
            row['tree_key'] = None
            groups[('visible', zone_key, english, None)].append(row)
            rows[aid] = row
        else:
            raise ValueError(
                'playable client area %s %r has no zone (territory %s)'
                % (aid, english, area['territory']))

    leaves = {}
    zone_merged = {}
    for group_key, members in sorted(groups.items()):
        kind, zone_key, english, reason = group_key
        members.sort(key=lambda row: int(row['id'], 16))
        canonical = members[0]
        ids = [row['id'] for row in members]
        if kind == 'hidden':
            key = 'area:%s:%s' % (zone_key[5:], english)
            leaves[key] = {
                'labels': dict(canonical['name']),
                'parent': zone_key,
                'icon': canonical['icon'],
                'client_ids': ids,
                'hidden': True,
                'hidden_reason': reason,
            }
            for row in members:
                row['tree_key'] = key
            continue
        if english == zone_key[5:]:
            key = zone_key
            zone_merged[zone_key] = {
                'icon': canonical['icon'],
                'client_ids': ids,
            }
            for index, row in enumerate(members):
                row['tree_key'] = key
                row['merged_into'] = key
                if index:
                    row['status'] = 'duplicate'
                    row['duplicate_of'] = canonical['id']
            continue
        key = 'area:%s:%s' % (zone_key[5:], english)
        leaves[key] = {
            'labels': dict(canonical['name']),
            'parent': zone_key,
            'icon': canonical['icon'],
            'client_ids': ids,
        }
        for index, row in enumerate(members):
            row['tree_key'] = key
            if index:
                row['status'] = 'duplicate'
                row['duplicate_of'] = canonical['id']

    # Legacy key aliases must point at real nodes of the new tree.
    for old_key, new_key in LEGACY_AREA_ALIASES.items():
        if new_key not in leaves and new_key not in zone_merged:
            raise ValueError('area alias target missing: %s -> %s'
                             % (old_key, new_key))

    # Lookup for the path builder: folded English name -> canonical name.
    name_lookup = {}
    zones_by_area = defaultdict(set)
    for key, leaf in leaves.items():
        canonical_name = (leaf['labels'].get('en') or '').strip()
        zones_by_area[canonical_name].add(leaf['parent'][5:])
        folded = fold(canonical_name)
        name_lookup[folded] = canonical_name
        name_lookup[fold(canonical_name)] = canonical_name
    for alias, canonical in AREA_NAME_ALIASES.items():
        name_lookup[fold(alias)] = canonical
    # A self-merged client area resolves to its zone, not a separate leaf.
    for zone_key in zone_merged:
        canonical_name = zone_key[5:]
        zones_by_area[canonical_name].add(canonical_name)
        name_lookup[fold(canonical_name)] = canonical_name

    names_count = Counter((row['name'].get('en') or '').strip()
                          for row in rows.values())
    duplicate_names = sum(1 for count in names_count.values() if count > 1)
    duplicate_extra = sum(count - 1 for count in names_count.values() if count > 1)
    status_counts = Counter(row['status'] for row in rows.values())
    hidden_reasons = Counter(row.get('hidden_reason') for row in rows.values()
                             if row['status'] == 'hidden')
    merged_rows = sum(1 for row in rows.values() if row.get('merged_into'))
    hidden_tree = sum(1 for leaf in leaves.values() if leaf.get('hidden'))
    counts = {
        'regions': len(regions),
        'territories': len(territories),
        'territory_names': len({(t['name'].get('en') or '') for t in territories.values()}),
        'areas': len(rows),
        'area_names': len(names_count),
        'duplicate_names': duplicate_names,
        'duplicate_extra_rows': duplicate_extra,
        'assigned': status_counts.get('assigned', 0),
        'duplicate': status_counts.get('duplicate', 0),
        'hidden': status_counts.get('hidden', 0),
        'assigned_to_area': status_counts.get('assigned', 0) - len(zone_merged),
        'assigned_to_zone': len(zone_merged),
        'duplicate_to_area': (status_counts.get('duplicate', 0)
                              - (merged_rows - len(zone_merged))),
        'duplicate_to_zone': merged_rows - len(zone_merged),
        'hidden_test': hidden_reasons.get('test', 0),
        'hidden_placeholder': hidden_reasons.get('placeholder', 0),
        'merged_into_zone_rows': merged_rows,
        'merged_into_zone_zones': len(zone_merged),
        'tree_area_nodes': len(leaves),
        'hidden_in_tree': hidden_tree,
        'unmapped_hidden': sum(1 for row in rows.values()
                               if row['status'] == 'hidden' and not row['zone']),
        'area_tree_assigned_rows': sum(1 for row in rows.values()
                                       if row['tree_key']),
    }
    return {
        'regions': regions,
        'territories': territories,
        'rows': rows,
        'leaves': leaves,
        'zone_merged': zone_merged,
        'aliases': dict(LEGACY_AREA_ALIASES),
        'name_lookup': name_lookup,
        'zones_by_area': {name: sorted(zones) for name, zones in zones_by_area.items()},
        'counts': counts,
    }


def resolve_area_name(model, name):
    """Canonical English client area name for a category spelling, or None."""
    if not name:
        return None
    return model['name_lookup'].get(fold(name))


def payload(model, source_path=None):
    counts = dict(model['counts'])
    result = {
        'schema': SCHEMA,
        'generator_version': __version__,
        'kind': 'areas',
        'count': len(model['rows']),
        'sources': ({} if source_path is None else
                    {Path(source_path).name: hashlib.sha256(
                        Path(source_path).read_bytes()).hexdigest()}),
        'counts': counts,
        'regions': model['regions'],
        'territories': model['territories'],
        'areas': model['rows'],
    }
    return result


def build(source, catalogue_path=None, zone_keys=None):
    source = Path(source)
    raw = json.loads(source.read_text(encoding='utf-8'))
    if zone_keys is None:
        catalogue = json.loads(Path(catalogue_path).read_text(encoding='utf-8'))
        zone_keys = {entry['key'] for entry in catalogue.get('area_tree') or []
                     if str(entry.get('key', '')).startswith('zone:')}
    model = build_model(raw, zone_keys)
    result = payload(model, source)
    if catalogue_path is not None:
        catalogue = json.loads(Path(catalogue_path).read_text(encoding='utf-8'))
        tree_keys = {entry['key'] for entry in catalogue.get('area_tree') or []}
        missing = sorted({row['tree_key'] for row in model['rows'].values()
                          if row.get('tree_key') and row['tree_key'] not in tree_keys})
        if missing:
            raise ValueError('areas.json tree keys missing from catalogue: %s'
                             % missing[:10])
        for key in model['leaves']:
            if key not in tree_keys:
                raise ValueError('client area node missing from catalogue: %s' % key)
        for key in model['zone_merged']:
            if key not in tree_keys:
                raise ValueError('merged zone node missing from catalogue: %s' % key)
        if catalogue.get('area_aliases') != model['aliases']:
            raise ValueError('catalogue area_aliases do not match the area model')
    return result


def main():
    cache = Path.home() / '.cache/llb-catalogue'
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--export', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/full-dat-en-de-fr-2026-12-09',
                        help='export directory containing areas.json')
    parser.add_argument('--catalogue', type=Path, default=cache / 'catalogue.json')
    parser.add_argument('--output', type=Path, default=cache / 'areas.json')
    args = parser.parse_args()
    result = build(args.export / 'areas.json', args.catalogue)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n',
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('areas: %(areas)d rows, %(area_names)d names, %(assigned)d assigned, '
          '%(duplicate)d duplicate, %(hidden)d hidden, %(tree_area_nodes)d client area nodes'
          % result['counts'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
