
import _path  # noqa: F401  (repository root on sys.path)
"""Read-only consistency check; does not certify in-game availability or map accuracy."""
import argparse
import json
import math
from pathlib import Path


def validate(root):
    manifest = json.loads((root / 'manifest.json').read_text())
    seen, achievement_ids, actual = set(), set(), {}
    for kind in ('quests', 'deeds', 'areas', 'landmarks', 'unclassified'):
        rows = json.loads((root / (kind + '.json')).read_text())
        actual[kind] = len(rows)
        for row in rows:
            if row['id'] in seen:
                raise ValueError('Duplicate normalized ID: ' + row['id'])
            seen.add(row['id'])
            if kind in ('quests', 'deeds'):
                achievement_ids.add(row['id'])
    if actual != manifest['counts']:
        raise ValueError('Manifest counts differ from files')
    errors = json.loads((root / 'errors.json').read_text())
    if len(errors) != manifest['errors']:
        raise ValueError('Manifest error count differs')
    if len(seen) + len(errors) != manifest['records_received']:
        raise ValueError('Record accounting mismatch')
    locations = json.loads((root / 'locations.json').read_text()) if (root / 'locations.json').exists() else []
    invalid = 0
    for row in locations:
        pos = row.get('position')
        if pos is None or any(not isinstance(pos.get(axis), (float, int)) or not math.isfinite(pos[axis])
                              for axis in ('longitude', 'latitude')):
            invalid += 1
    translations, baseline = {}, None
    for language in manifest['languages']:
        path = root / ('texts_' + language + '.json')
        rows = json.loads(path.read_text()) if path.exists() else []
        keys = {(r['id'], tuple(r['property_path'])) for r in rows}
        if len(keys) != len(rows):
            raise ValueError('Duplicate translation keys: ' + language)
        if any(r['id'] not in seen for r in rows):
            raise ValueError('Translation has unknown source ID: ' + language)
        if baseline is not None and keys != baseline:
            raise ValueError('Language ID/property sets differ: ' + language)
        if baseline is None:
            baseline = keys
        translations[language] = {'fields': len(rows),
                                  'empty_or_null': sum(r['text'] is None or r['text'] == '' for r in rows)}
    return {'counts_match': True, 'records_accounted': len(seen) + len(errors),
            'source_errors': len(errors), 'location_rows': len(locations),
            'invalid_or_absent_positions': invalid,
            'location_ids_not_in_this_export': len({row['id'] for row in locations} - achievement_ids),
            'translations': translations, 'language_keys_match': True,
            'map_accuracy_verified': False,
            'note': 'References may intentionally include IDs outside a subset; no guessed repairs.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export', type=Path)
    args = parser.parse_args()
    print(json.dumps(validate(args.export), indent=2))
