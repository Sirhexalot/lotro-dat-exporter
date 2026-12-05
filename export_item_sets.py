#!/usr/bin/env python3
"""Set data for the item hand-off: names, members and resolved bonuses.

Reads the full item export (`items-<date>/items.json`) and the client stat
labels/progressions. Writes `gegenstand-sets.json` next to the item details.

The set itself is not an item; it is the "Zusammenhang" block on an item page.
"""
import argparse
import json
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Companion lore folder, holding stats.xml and progressions.xml.
# Set it with --lore or the LOTRO_LORE environment variable.
LORE = Path(os.environ['LOTRO_LORE']) if os.environ.get('LOTRO_LORE') else None


def load_stats():
    text = (LORE / 'stats.xml').read_text(encoding='utf-8')
    by_name = {}
    for raw in re.findall(r'<stat\b([^>]*)/>', text):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', raw))
        for key in (attrs.get('key'), attrs.get('legacyKey'), attrs.get('name')):
            if key:
                by_name.setdefault(key.lower(), attrs.get('id'))
    return by_name


def load_progressions():
    out = {}
    text = (LORE / 'progressions.xml').read_text(encoding='utf-8')
    for ident, body in re.findall(r'<linearInterpolationProgression identifier="(\d+)"[^>]*>(.*?)</linearInterpolationProgression>', text, re.S):
        points = [(int(x), float(y)) for x, y in re.findall(r'<point x="(\d+)" y="([^"]+)"/>', body)]
        if points:
            out[ident] = points
    return out


def value(points, level):
    if not points:
        return None
    if level <= points[0][0]:
        return points[0][1]
    if level >= points[-1][0]:
        return points[-1][1]
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        if x1 <= level <= x2:
            return y1 + (y2 - y1) * (level - x1) / (x2 - x1) if x2 != x1 else y1
    return points[-1][1]


def main():
    global LORE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--items', type=Path, required=True,
                        help='items.json of an export_items.py run')
    parser.add_argument('--lore', type=Path, default=LORE,
                        help='LOTRO Companion lore folder (stats.xml, progressions.xml)')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    LORE = args.lore
    if LORE is None:
        parser.error('--lore is required (or set LOTRO_LORE)')
    data = json.loads(args.items.read_text(encoding='utf-8'))
    by_name = load_stats()
    progressions = load_progressions()
    out = {}
    for ident, entry in data.get('sets', {}).items():
        level = entry.get('l') or entry.get('x') or 1
        bonuses = []
        for count, stats in entry.get('b') or []:
            resolved = []
            for name, scaling in stats:
                stat_id = by_name.get(str(name).lower())
                number = value(progressions.get(str(scaling)), int(level))
                if not stat_id or number is None:
                    continue
                resolved.append([int(stat_id), int(number + 0.5) if number >= 0 else -int(-number + 0.5)])
            if resolved:
                bonuses.append([count, resolved])
        name = {}
        for lang in ('de', 'en', 'fr'):
            value_text = (entry.get('n') or {}).get(lang) or (entry.get('n') or {}).get('en') or ''
            value_text = re.sub(r'\s*\([^)]*(?:Stufe|Level|Niveau)[^)]*\)\s*$', '', value_text, flags=re.I).strip()
            name[lang] = value_text
        out[ident] = {
            'name': name,
            'level': entry.get('l') or entry.get('x'),
            'maxLevel': entry.get('x'),
            'items': entry.get('i') or [],
            'bonuses': bonuses,
        }
    payload = {
        'schema': 1,
        'note': 'Set context for item pages. Members are item IDs.',
        'sets': out,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print('written: %s (%d sets)' % (args.output, len(out)))


if __name__ == '__main__':
    main()
