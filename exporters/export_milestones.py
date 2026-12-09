"""Export the client's milestone and hunter camp site records (class 804)."""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
from pathlib import Path

from llb.dat.backend import read_records

MILESTONE_CLASS = 804


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    args = parser.parse_args()

    with args.inventory.open(encoding='utf-8') as inventory:
        rows = (line.split() for line in inventory)
        ids = sorted({row[0].upper() for row in rows
                      if len(row) >= 2 and int(row[1]) == MILESTONE_CLASS})
    if not ids:
        raise SystemExit('no class-%d records in %s' % (MILESTONE_CLASS, args.inventory))
    records, errors = read_records(args.client, args.languages.split(','), ids)
    if errors:
        raise SystemExit('DAT read failed for milestones: %s' % errors[0])
    for ident, record in records.items():
        if record.get('class_index') != MILESTONE_CLASS:
            raise SystemExit('%s is not class %d; check the client inventory'
                             % (ident, MILESTONE_CLASS))

    payload = {'schema': 1, 'kind': 'milestones-raw', 'count': len(records),
               'milestones': records}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('milestones: %d client records -> %s' % (len(records), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
