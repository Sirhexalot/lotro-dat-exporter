#!/usr/bin/env python3
"""Decode WState properties in Python and compare them with `raw.jsonl`.

The recorded export was written by the Java backend. This tool decodes the same
records with the Python property layer and reports every difference, so the port
can be checked against real data instead of guesses.

Usage:
    python3 tools/dat_properties.py --client "…/Der Herr der Ringe Online" \
        --raw ../lotro-data/full-dat-en-de-fr-2026-11-03/raw.jsonl --limit 50
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lotro_dat_exporter.dat import DatArchive
from lotro_dat_exporter.dat.jsonout import record_text
from lotro_dat_exporter.dat.properties import (DBPROPERTIES_OFFSET,
                                               PROPERTY_REGISTRY_ID,
                                               PropertyDecoder, load_registry)
from lotro_dat_exporter.dat.strings import (LOCALE_FILES, KnownVariables,
                                            StringsManager, TextContext)

SKIP_IDS = {0x0E000004}
SKIP_CLASSES = {2461}


def decode_record(archive: DatArchive, decoder: PropertyDecoder, record_id: int,
                  context=None):
    entry = archive.entry(record_id)
    if entry is None:
        return None, 'record missing'
    head = archive.read_prefix(entry, 8)
    if len(head) < 8:
        return None, 'record shorter than 8 bytes'
    class_index = struct.unpack_from('<I', head, 4)[0]
    if record_id in SKIP_IDS or class_index in SKIP_CLASSES:
        return None, 'special backend'
    data = archive.read(record_id + DBPROPERTIES_OFFSET)
    if data is None:
        return None, 'properties missing'
    try:
        properties = decoder.decode(data)
    except ValueError as error:
        return None, str(error)
    return (class_index, record_text(record_id, class_index, properties, context)), None


def open_strings(client: Path, languages, known: KnownVariables):
    """One strings manager per requested locale, read from the locale archives."""
    managers = {}
    for locale in languages:
        for name in LOCALE_FILES.get(locale, ()):
            path = client / name
            if path.is_file():
                managers[locale] = StringsManager(DatArchive(path).open(), known)
                break
        else:
            raise SystemExit('Locale archive not found for "%s" in %s' % (locale, client))
    return managers


def first_difference(want: str, got: str) -> str:
    for index, (left, right) in enumerate(zip(want, got)):
        if left != right:
            start = max(0, index - 60)
            return ('at %d\n  want: …%s\n  got:  …%s'
                    % (index, want[start:index + 60], got[start:index + 60]))
    if len(want) != len(got):
        return 'length %d != %d' % (len(want), len(got))
    return 'identical'


def without_strings(node):
    """Replace rendered string info by a marker, keeping only the structure."""
    if isinstance(node, dict):
        keys = set(node)
        if 'value' in keys and 'texts' in keys and keys <= {'value', 'texts', 'key'}:
            return '<string-info>'
        return {key: without_strings(value) for key, value in node.items()}
    if isinstance(node, list):
        return [without_strings(value) for value in node]
    return node


def same_structure(want: str, got: str) -> bool:
    return without_strings(json.loads(want)) == without_strings(json.loads(got))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--raw', type=Path, required=True,
                        help='raw.jsonl of the recorded Java export')
    parser.add_argument('--limit', type=int, default=0,
                        help='Stop after this many records (0 = all)')
    parser.add_argument('--show', type=int, default=5,
                        help='How many differences to print')
    parser.add_argument('--structure-only', action='store_true',
                        help='Ignore rendered strings and compare the structure only')
    parser.add_argument('--languages', nargs='+', default=['en', 'de', 'fr'],
                        help='Locales to render (the first one is the display locale)')
    args = parser.parse_args()

    archive_path = args.client / 'client_gamelogic.dat'
    if not archive_path.is_file():
        parser.exit(1, 'Archive not found: %s\n' % archive_path)
    if not args.raw.is_file():
        parser.exit(1, 'Recorded export not found: %s\n' % args.raw)

    known = KnownVariables.load()
    managers = {} if args.structure_only else open_strings(args.client, args.languages, known)
    context = None if args.structure_only else TextContext(managers, known, args.languages[0])

    compared = matched = skipped = 0
    differences = []
    try:
        with DatArchive(archive_path) as archive:
            registry = load_registry(archive.read(PROPERTY_REGISTRY_ID))
            decoder = PropertyDecoder(registry)
            print('Registry: %d definitions, %d locales'
                  % (len(registry), len(managers)), file=sys.stderr)
            with args.raw.open(encoding='utf-8') as source:
                for line in source:
                    line = line.rstrip('\n')
                    if not line.strip():
                        continue
                    record_id = int(line.split('"id":"', 1)[1][:8], 16)
                    result, reason = decode_record(archive, decoder, record_id, context)
                    if result is None:
                        skipped += 1
                        if args.show and reason not in ('record missing',):
                            print('skip %08X: %s' % (record_id, reason), file=sys.stderr)
                        continue
                    _, text = result
                    compared += 1
                    if text == line or (args.structure_only and same_structure(line, text)):
                        matched += 1
                    elif len(differences) < args.show:
                        differences.append((record_id, line, text))
                    if args.limit and compared >= args.limit:
                        break
    finally:
        for manager in managers.values():
            manager.archive.close()

    print('compared=%d matched=%d skipped=%d' % (compared, matched, skipped),
          file=sys.stderr)
    for record_id, want, got in differences:
        print('%08X differs: %s' % (record_id, first_difference(want, got)))
    return 0 if matched == compared else 1


if __name__ == '__main__':
    raise SystemExit(main())
