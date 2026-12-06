"""Stage 1 for travels: read the travel network and its NPCs from the DAT.

Uses the client inventory (id -> class) instead of rescanning the archives, and
the existing `DatSourceReader` to dump properties. Three passes:

1. class 1508 travel nodes and class 1724 NPCs,
2. the destinations and routes the nodes reference,
3. the route actions the routes reference.

Writes one `travel-raw.json`; stage 2 (`lotro_dat_exporter.catalogue.travel`)
turns it into the neutral travel entity.

    python3 export_travels.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --libraries "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ~/.cache/llb-travel-raw
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRAVEL_NODE_CLASS = 1508
NPC_CLASS = 1724
PLACES_DID = '0E000004'


def read_inventory(path):
    """class -> [ids] from the export's inventory.tsv."""
    classes = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        parts = line.split()
        if len(parts) < 2 or not parts[0]:
            continue
        classes.setdefault(int(parts[1]), []).append(parts[0].upper())
    return classes


def dump(client, libraries, ids, languages, work):
    """Run DatSourceReader for the given ids; return {id: record}."""
    ids = sorted(set(ids))
    ids_file = work / ('ids-%d.txt' % len(os.listdir(work)))
    ids_file.write_text('\n'.join(ids), encoding='utf-8')
    jars = []
    for stem in ('delta-lotro-dat-utils', 'delta-common', 'delta-json', 'slf4j-api'):
        matches = list(Path(libraries).glob(stem + '-[0-9]*.jar'))
        if len(matches) != 1:
            raise SystemExit('Need exactly one %s jar in %s' % (stem, libraries))
        jars.append(str(matches[0].resolve()))
    classpath = os.pathsep.join(jars)
    subprocess.run(['javac', '--release', '8', '-cp', classpath, '-d', str(work),
                    str(HERE / 'DatSourceReader.java')], check=True)
    out = work / (ids_file.stem + '.jsonl')
    with out.open('wb') as handle:
        subprocess.run(['java', '-cp', str(work) + os.pathsep + classpath,
                        'DatSourceReader', str(client), ','.join(languages), str(ids_file)],
                       stdout=handle, check=True)
    records = {}
    errors = []
    for line in out.read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        if 'error' in row:
            errors.append(row)
            continue
        records[row['id']] = row
    return records, errors


def array(value):
    return value if isinstance(value, list) else []


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', nargs='+', default=['de', 'en', 'fr'])
    args = parser.parse_args()

    inventory = read_inventory(args.inventory)
    node_ids = inventory.get(TRAVEL_NODE_CLASS) or []
    npc_ids = inventory.get(NPC_CLASS) or []
    if not node_ids or not npc_ids:
        raise SystemExit('inventory has no travel nodes or NPCs')

    with tempfile.TemporaryDirectory(prefix='lotro-travel-') as folder:
        work = Path(folder)
        first, errors = dump(args.client, args.libraries,
                             node_ids + npc_ids + [PLACES_DID], args.languages, work)
        nodes = {ident: row for ident, row in first.items()
                 if row.get('class_index') == TRAVEL_NODE_CLASS}
        npcs = {ident: row for ident, row in first.items()
                if row.get('class_index') == NPC_CLASS}
        places = {row['name']: row for row in (first.get(PLACES_DID) or {}).get('places') or []}

        referenced = set()
        for row in nodes.values():
            props = row.get('properties') or {}
            for key in ('TravelHomeLocation',):
                if props.get(key) is not None:
                    referenced.add('%08X' % int(props[key]))
            for value in array(props.get('TravelHomeLocationsArray')):
                referenced.add('%08X' % int(value))
            for entry in array(props.get('TravelDestinationRecordArray')):
                if isinstance(entry, dict) and entry.get('TravelDestinationRoute') is not None:
                    referenced.add('%08X' % int(entry['TravelDestinationRoute']))
        second, more_errors = dump(args.client, args.libraries, referenced,
                                   args.languages, work)
        errors.extend(more_errors)

        actions = set()
        for row in second.values():
            props = row.get('properties') or {}
            for action in array(props.get('TravelRoute_ActionArray')):
                actions.add('%08X' % int(action))
        third, more_errors = dump(args.client, args.libraries, actions,
                                  args.languages, work)
        errors.extend(more_errors)

    destinations, routes = {}, {}
    for ident, row in second.items():
        props = row.get('properties') or {}
        if 'TravelDisplayName' in props:
            destinations[ident] = row
        elif 'TravelRoute_Destination' in props:
            routes[ident] = row

    travel_npcs = {ident: row for ident, row in npcs.items()
                   if (row.get('properties') or {}).get('TravelWebWC') is not None}

    result = {
        'schema': 1,
        'kind': 'travel-raw',
        'created_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'sources': {
            'inventory.tsv': hashlib.sha256(Path(args.inventory).read_bytes()).hexdigest(),
        },
        'nodes': nodes,
        'npcs': travel_npcs,
        'destinations': destinations,
        'routes': routes,
        'actions': third,
        'places': places,
        'errors': errors,
        'counts': {
            'nodes': len(nodes),
            'nodes_with_home': sum(1 for row in nodes.values()
                                   if (row.get('properties') or {}).get('TravelHomeLocation') is not None),
            'npcs_total': len(npcs),
            'travel_npcs': len(travel_npcs),
            'destinations': len(destinations),
            'routes': len(routes),
            'actions': len(third),
            'places': len(places),
            'errors': len(errors),
        },
    }
    args.output.mkdir(parents=True, exist_ok=True)
    target = args.output / 'travel-raw.json'
    temp = target.with_name(target.name + '.new')
    with temp.open('w', encoding='utf-8') as handle:
        json.dump(result, handle, ensure_ascii=False, separators=(',', ':'))
        handle.write('\n')
    temp.replace(target)
    print(json.dumps(result['counts'], ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
