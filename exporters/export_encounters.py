"""Stage 1 for encounters: every client encounter template, classes 2651 and 1368.

`PrivateEncounterTemplate` is the client's shared record for missions, the
instance finder's templates, prototypes and private instance templates. This
export keeps every record of both classes together, with its class index and
full properties intact, so the catalogue stage can account for all of them:

* class 2651 has 586 records: 415 carry `PrivateEncounterTemplate_EncounterType
  = 1` (missions), 170 carry the instance finder's `WorldJoin_*` fields (one of
  them the category-0 render template) and one (`Skirmish: Prototype`) has
  neither;
* class 1368 has 993 records: 3 carry `WorldJoin_EncounterType = 6` (the two
  Muckle templates and `PVMP_TEST: Arena`), the other 990 are private instance
  templates.

The two WorldJoin enum tables (`WJEncounterCategory` 587203408 and
`WJEncounterType` 587203337) are read from the client and stored beside the
records, exactly as `export_instance_finder.py` resolves them. Nothing comes
from Red Book or any other third-party table.

    python3 exporters/export_encounters.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-12-09/inventory.tsv \
        --output ../lotro-data/encounters-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
import sys
from pathlib import Path

from llb.dat.backend import read_records
from export_instance_finder import read_labels

TEMPLATE_CLASS = 2651
INSTANCE_CLASS = 1368
TEMPLATE_CLASSES = (TEMPLATE_CLASS, INSTANCE_CLASS)
LABEL_ENUMS = ('WJEncounterCategory', 'WJEncounterType')
LANGUAGES = ('de', 'en', 'fr')


def build(rows, labels=None):
    """One record per class-2651/1368 template, keyed by the client id."""
    records = {}
    counts = {'class_2651': 0, 'class_1368': 0}
    for row in rows:
        class_index = row.get('class_index')
        if class_index not in TEMPLATE_CLASSES:
            continue
        records[row['id']] = row
        counts['class_%d' % class_index] += 1
    return {
        'schema': 1,
        'kind': 'encounters-raw',
        'source': 'client DAT classes 2651 and 1368 (PrivateEncounterTemplate)',
        'classes': list(TEMPLATE_CLASSES),
        'count': len(records),
        'counts': counts,
        'labels': labels or {},
        'records': records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True,
                        help='inventory.tsv of the same client export')
    parser.add_argument('--languages', default='en,de,fr')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/encounters-raw.json')
    args = parser.parse_args()
    languages = tuple(args.languages.split(','))
    ids = []
    with args.inventory.open(encoding='utf-8') as handle:
        for line in handle:
            fields = line.split()
            if len(fields) >= 2 and int(fields[1]) in TEMPLATE_CLASSES:
                ids.append(fields[0].upper())
    if not ids:
        raise SystemExit('No private encounter templates in %s' % args.inventory)
    records, errors = read_records(args.client, languages, ids)
    if errors:
        raise SystemExit('DAT read failed: %s' % errors[0])
    all_labels = read_labels(args.client, languages)
    labels = {name: all_labels[name] for name in LABEL_ENUMS}
    result = build(list(records.values()), labels)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n',
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('encounters raw: %(class_2651)d class 2651, %(class_1368)d class 1368 -> %(path)s'
          % {**result['counts'], 'path': args.output})
    return 0


if __name__ == '__main__':
    sys.exit(main())
