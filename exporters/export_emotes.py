"""Emotes: every class-1049 record of the client.

An emote carries its command (`Emote_CommandString`), the text a player sees
(`Emote_Description`), where it comes from (`Emote_SourceText`), whether it
must be granted (`Emote_MustBeGranted`), whether it works mounted
(`Emote_AllowedWhileMounted`), its icon and the mounted script id. The
inventory holds 276 records.

All properties are kept; the catalogue stage decides what it publishes.

    python3 exporters/export_emotes.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/inventory-2026-12-09.tsv \
        --output ../lotro-data/emotes-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

EMOTE_CLASS = 1049


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()

    ids = []
    with Path(args.inventory).open(encoding='utf-8') as handle:
        for line in handle:
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit() and int(parts[1]) == EMOTE_CLASS:
                ids.append(parts[0].upper())
    if not ids:
        raise SystemExit('no class-%d emote records in %s' % (EMOTE_CLASS, args.inventory))

    records, errors = read_records(args.client, args.languages.split(','), sorted(ids))
    if errors:
        raise SystemExit('DAT read failed for emotes: %s' % errors[0])
    wrong = sorted(ident for ident, row in records.items()
                   if row.get('class_index') != EMOTE_CLASS)
    if wrong:
        raise SystemExit('records of another class: %s' % ', '.join(wrong[:5]))
    result = {'schema': 1, 'kind': 'emotes-raw', 'count': len(records),
              'emotes': records}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('emotes: %d records -> %s' % (len(records), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
