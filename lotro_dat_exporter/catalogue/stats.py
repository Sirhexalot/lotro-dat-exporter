"""Stage 2 for stats: the client's property metadata as a neutral catalogue.

Reads the JSONL of `export_stats.py` and applies the tables that LOTRO
Companion's `MainStatsLoader` uses (mappings, premium order, percentage
overrides, legacy labels, custom stats), kept in `stats_tables.json` with its
Apache 2.0 provenance.

    python3 -m lotro_dat_exporter.catalogue.stats \
        --source ../lotro-data/stats-raw.jsonl --output ../lotro-data/stats.json
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

SCHEMA = 1
TABLES = Path(__file__).with_name('stats_tables.json')

TYPES = {
    'Array': 'ARRAY',
    'Bit Field': 'BITFIELD',
    'Bit Field 32bits': 'BITFIELD',
    'Bit Field 64bits': 'BITFIELD',
    'Data File ID': 'DID',
    'Enum Mapper': 'ENUM',
    'Float': 'FLOAT',
    'Int': 'INTEGER',
    'String': 'STRING',
    'boolean': 'BOOLEAN',
}
DURATIONS = {268437571, 268437808, 268436396, 268459005}
REGEN = {268438584, 268435801, 268437934, 268435577}


def normalize(text):
    if text is None:
        return None
    text = html.unescape(str(text)).replace('\\n', '\n').strip(' \t\r\n')
    return text or None


def max_digits(ident, below):
    if not below and ident in DURATIONS:
        return 2
    if ident in (268439616, 268436768):
        return 3
    if below:
        return 2
    if ident in REGEN:
        return 3
    return 0


def build(source, output, tables_path=TABLES):
    tables = json.loads(Path(tables_path).read_text(encoding='utf-8'))
    mappings = tables['mappings']
    premium = tables['premium']
    labels = tables.get('legacy_labels_languages') or {'en': tables['legacy_labels']}
    percentages = set(tables['percentage'])
    stats = []
    for line in Path(source).read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        key = record['key']
        stype = TYPES.get(record['type'], 'OTHER')
        names = {lang: normalize((record.get('names') or {}).get(lang))
                 for lang in ('de', 'en', 'fr')}
        entry = {
            'id': record['id'],
            'key': key,
            'type': stype,
            'percentage': bool(record['percentage']),
            'names': names,
        }
        legacy_key = mappings.get(key)
        if legacy_key:
            entry['legacy_key'] = legacy_key
            label = normalize(labels.get('en', {}).get(legacy_key))
            if label and label != names.get('en'):
                entry['legacy_name'] = label
        if stype == 'FLOAT':
            entry['max_digits_below1'] = max_digits(record['id'], True)
            entry['max_digits_above1'] = max_digits(record['id'], False)
        stats.append(entry)

    for custom in tables['custom']:
        key = custom['key']
        legacy_names = {lang: normalize(labels.get(lang, {}).get(key))
                        for lang in ('de', 'en', 'fr')}
        names = {lang: legacy_names.get(lang) or legacy_names.get('en')
                 for lang in ('de', 'en', 'fr')}
        entry = {
            'id': custom['id'],
            'key': key,
            'legacy_key': key,
            'type': custom['type'],
            'percentage': bool(custom['percentage']),
            'names': names,
            'custom': True,
        }
        if custom['type'] == 'FLOAT':
            entry['max_digits_below1'] = 2
            entry['max_digits_above1'] = 0
        stats.append(entry)

    for entry in stats:
        if entry.get('legacy_key') in percentages:
            entry['percentage'] = True
        legacy_key = entry.get('legacy_key')
        if legacy_key in premium:
            entry['index'] = premium.index(legacy_key)

    stats.sort(key=lambda entry: (entry.get('index') is None,
                                  entry.get('index', 0), entry['id']))
    result = {
        'schema': SCHEMA,
        'kind': 'stats',
        'count': len(stats),
        'tables_source': tables.get('source'),
        'stats': stats,
    }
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
                        default=Path.home() / 'Developer/Lotro/lotro-data/stats-raw.jsonl')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data/stats.json')
    args = parser.parse_args()
    result = build(args.source, args.output)
    print('stats: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
