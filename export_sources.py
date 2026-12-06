"""Plugin-independent LOTRO source export, read straight from the client.

Records, properties and texts are decoded in Python; normalization operates on
raw JSONL, so a different backend could replace it. Only the class-2461 geo
record still needs the Java decoder (`--libraries`).
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from lotro_dat_exporter.dat import DatArchive
from lotro_dat_exporter.dat.backend import NEEDS_WSTATE, DatSource
from lotro_dat_exporter.dat.inventory import wstate_inventory

# The classes the export covers; the rest of the archive is not decoded.
CLASSES = {1398, 180, 690, 691, 692, 1210, 1683, 1788, 2119, 2395, 2461}
JARS = ('delta-lotro-dat-utils', 'delta-common', 'delta-json', 'slf4j-api')


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def normalize(record):
    props = record['properties']
    if 'Quest_Name' in props or 'Quest_IsAccomplishment' in props:
        flag = props.get('Quest_IsAccomplishment')
        kind = 'deeds' if flag == 1 else 'quests'
        title, description = props.get('Quest_Name'), props.get('Quest_Description')
    elif record.get('class_index') in (180, 690, 691, 692) or any(name in props for name in ('Area_Name', 'Area_Territory', 'Area_RegionID', 'Dungeon_Name')):
        kind = 'areas'
        title = props.get('Area_Name', props.get('Dungeon_Name'))
        description = None
    elif record.get('class_index') == 1210:
        kind, title, description = 'landmarks', props.get('Landmark_Name', props.get('Name')), None
    else:
        kind, title, description = 'unclassified', None, None
    return kind, {'id': record['id'], 'class_index': record.get('class_index'), 'title': title, 'description': description,
                  'objectives': props.get('Quest_ObjectiveArray'),
                  'properties': props}


def export(raw_path, output):
    groups = {name: [] for name in ('quests', 'deeds', 'areas', 'landmarks', 'unclassified')}
    errors, translations, locations = [], {}, []

    def collect(value, ident, path):
        if isinstance(value, dict):
            if isinstance(value.get('texts'), dict):
                for language, text in value['texts'].items():
                    translations.setdefault(language, []).append(
                        {'id': ident, 'property_path': path, 'text': text})
            for key, child in value.items():
                if key != 'texts':
                    collect(child, ident, path + [key])
        elif isinstance(value, list):
            for i, child in enumerate(value):
                collect(child, ident, path + [i])

    seen = set()
    with raw_path.open(encoding='utf-8') as source:
        for line in source:
            record = json.loads(line)
            if record['id'] in seen:
                raise ValueError('Duplicate backend ID: ' + record['id'])
            seen.add(record['id'])
            if 'error' in record:
                errors.append(record)
                continue
            kind, normalized = normalize(record)
            groups[kind].append(normalized)
            locations.extend(record['properties'].get('QuestEventTargetLocations', []))
            collect(record['properties'], record['id'], [])
    for name, records in groups.items():
        write_json(output / (name + '.json'), records)
    for language, records in translations.items():
        write_json(output / ('texts_' + language + '.json'), records)
    write_json(output / 'errors.json', errors)
    write_json(output / 'locations.json', locations)
    return {'counts': {name: len(records) for name, records in groups.items()},
            'errors': len(errors), 'locations': len(locations), 'records_received': len(seen)}



def resolve_jars(directory):
    jars = []
    for stem in JARS:
        matches = list(Path(directory).glob(stem + '-[0-9]*.jar'))
        if len(matches) != 1:
            raise ValueError('Need exactly one version of ' + stem + ' in library directory')
        jars.append(matches[0].resolve())
    return jars


def java_geo_records(client, languages, libraries, ids, work):
    """Decode the class-2461 geo record, which is still a Java-only WState graph."""
    jars = resolve_jars(libraries)
    classpath = os.pathsep.join(str(jar) for jar in jars)
    subprocess.run(['javac', '--release', '8', '-cp', classpath, '-d', str(work),
                    str(Path(__file__).with_name('DatSourceReader.java'))],
                   check=True, capture_output=True)
    (work / 'geo-ids.txt').write_text('\n'.join(ids), encoding='utf-8')
    result = subprocess.run(
        ['java', '-cp', str(work) + os.pathsep + classpath, 'DatSourceReader',
         str(Path(client).resolve()), ','.join(languages), str(work / 'geo-ids.txt')],
        check=True, capture_output=True, text=True)
    return [line for line in result.stdout.splitlines() if line.strip()], jars


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, default=None,
                        help='Directory with the four JARs; only the class-2461 geo '
                             'record still needs the Java backend')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--ids', type=Path, help='One hexadecimal source ID per line; # comments allowed')
    mode.add_argument('--discover', action='store_true', help='Inventory client_gamelogic.dat and select quest/geography classes')
    parser.add_argument('--languages', nargs='+', choices=['de', 'en', 'fr'], default=['de'])
    parser.add_argument('--output', type=Path, required=True, help='Must not exist')
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise ValueError('Output directory already exists')
        def source_stamp():
            paths = [args.client / 'client_gamelogic.dat', args.client / 'client_general.dat']
            paths += [args.client / ('client_local_' + ('English' if loc == 'en' else loc.upper()) + '.dat')
                      for loc in dict.fromkeys(args.languages)]
            paths += list(args.client.glob('client_*aux*.dat*'))
            return [{'file': p.name, 'size': p.stat().st_size, 'mtime_ns': p.stat().st_mtime_ns}
                    for p in sorted(set(paths)) if p.is_file()]
        initial_stamp = source_stamp()
        installed = {p.name.lower() for p in args.client.iterdir() if p.is_file()}
        missing = [loc for loc in args.languages
                   if ('client_local_' + ('english' if loc == 'en' else loc) + '.dat') not in installed]
        if missing:
            raise ValueError('Client language archives not installed: ' + ', '.join(missing))
        ids = []
        for line in (args.ids.read_text(encoding='utf-8').splitlines() if args.ids else []):
            line = line.split('#', 1)[0].strip()
            if not line:
                continue
            if not re.fullmatch(r'(?:0[xX])?[0-9a-fA-F]{8}', line):
                raise ValueError('Expected 8-digit hex ID: ' + line)
            ids.append(f'{int(line, 16):08X}')
        ids = list(dict.fromkeys(ids))
        if not ids and not args.discover:
            raise ValueError('No source IDs supplied')

        with tempfile.TemporaryDirectory(prefix='lotro-source-') as tmp:
            work = Path(tmp)
            skipped, lines = [], []
            with DatSource(args.client, args.languages) as source:
                if args.discover:
                    rows, _ = wstate_inventory(source.archive)
                    (work / 'inventory.tsv').write_text(
                        ''.join('%08X\t%d\n' % row for row in rows), encoding='utf-8')
                    ids = ['%08X' % file_id for file_id, class_index in rows
                           if class_index in CLASSES]
                    if not ids:
                        raise ValueError('Archive inventory selected no source IDs')
                for record_id in ids:
                    text, reason = source.record(int(record_id, 16))
                    if text is None:
                        skipped.append((record_id, reason))
                    else:
                        lines.append(text)

            libraries = []
            geo_ids = [record_id for record_id, reason in skipped if reason == NEEDS_WSTATE]
            if geo_ids:
                if args.libraries is None:
                    print('Skipping the WState geo record(s) %s; pass --libraries to '
                          'decode them with the Java backend.' % ', '.join(geo_ids),
                          file=sys.stderr)
                else:
                    extra, libraries = java_geo_records(
                        args.client, args.languages, args.libraries, geo_ids, work)
                    lines.extend(extra)
                    skipped = [entry for entry in skipped if entry[1] != NEEDS_WSTATE]

            if source_stamp() != initial_stamp:
                raise ValueError('Client archives changed during export; stop the launcher and retry')
            (work / 'raw.jsonl').write_text(
                ''.join(line + '\n' for line in lines), encoding='utf-8')

            # Prepare in temporary storage; publish only a complete export.
            staged = work / 'export'
            staged.mkdir()
            report = export(work / 'raw.jsonl', staged)
            if report['records_received'] != len(ids) - len(skipped):
                raise ValueError('Backend record count differs from requested IDs')
            if sum(report['counts'].values()) == 0:
                raise ValueError('No records decoded; no export published')
            shutil.copy2(work / 'raw.jsonl', staged / 'raw.jsonl')
            if args.discover:
                shutil.copy2(work / 'inventory.tsv', staged / 'inventory.tsv')
            report.update(schema_version=1,
                          backend='python-dat' + ('+java-geo' if libraries else ''),
                          source_archives=initial_stamp,
                          created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                          requested_ids=len(ids), languages=args.languages,
                          scope=('all actual gamelogic WState entries in supported quest/geography classes'
                                 if args.discover else 'explicit IDs only, not a complete client catalogue'),
                          skipped=[{'id': record_id, 'reason': reason} for record_id, reason in skipped],
                          libraries=[{'file': p.name, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                                     for p in libraries])
            write_json(staged / 'manifest.json', report)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            # Copy next to the destination, then move the finished directory into
            # place: a run that dies while copying leaves no half export behind.
            publishing = args.output.parent / ('.' + args.output.name + '.partial')
            if publishing.exists():
                shutil.rmtree(publishing)
            publishing.mkdir()
            try:
                for path in staged.iterdir():
                    shutil.copy2(path, publishing / path.name)
                os.rename(publishing, args.output)
            except OSError:
                shutil.rmtree(publishing, ignore_errors=True)
                raise
            print(json.dumps(report, ensure_ascii=False, indent=2))
    except (ValueError, OSError, subprocess.CalledProcessError, json.JSONDecodeError) as error:
        parser.exit(1, 'Error: ' + str(error) + '\n')


if __name__ == '__main__':
    main()
