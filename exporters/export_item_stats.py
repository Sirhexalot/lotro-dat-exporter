#!/usr/bin/env python3
"""Item stat bonuses from the client data: what a ring, a helm or a sword gives.

The item export (`export_items.py`) carries the item itself, but not its bonuses.
Those live in the DAT's item records as `<stat name="MIGHT" scaling="…"/>`, and
the number behind it is a level progression. This script reads the DAT-derived
lore files that LOTRO Companion ships (the same door `game_maps.py` and the
travel planner already use) and writes one JSON per run:

    {"items": {"70019363": {"l": 5, "s": [["MIGHT", 12], …]}},
     "labels": {"de": {"MIGHT": "Macht"}, "en": {…}, "fr": {…}},
     "manifest": {…}}

* the stat name is the game's own legacy key; its translation comes from
  `labels/<language>/stats.xml` via the numeric id in `stats.xml`
* the value is the linear interpolation of the stat's progression at the item's
  level, rounded; no value is invented where a progression is missing

Read-only. Nothing is written into the client.

Usage:
    python3 exporters/export_item_stats.py --lore "/path/to/lore" --output ../items-stats-2026-11-08
"""
import argparse
import os
import json
import re
from datetime import datetime, timezone
from pathlib import Path

# Companion lore folder; override with --lore or LOTRO_LORE.
DEFAULT_LORE = Path(os.environ['LOTRO_LORE']) if os.environ.get('LOTRO_LORE') else None
SPRACHEN = ('de', 'en', 'fr')


def stat_ids(lore):
    """Legacy stat key -> numeric id, from the game's stat table."""
    text = (lore / 'stats.xml').read_text(encoding='utf-8')
    aus = {}
    for treffer in re.finditer(r'<stat [^>]*?id="(-?\d+)"[^>]*?>', text):
        block = treffer.group(0)
        legacy = re.search(r'legacyKey="([A-Z_0-9]+)"', block)
        if legacy:
            aus[legacy.group(1)] = treffer.group(1)
    return aus


def stat_labels(lore, sprache):
    """Numeric stat id -> name in one language."""
    datei = lore / 'labels' / sprache / 'stats.xml'
    if not datei.is_file():
        return {}
    return {k: v for k, v in re.findall(r'<label key="(-?\d+)" value="([^"]*)"',
                                        datei.read_text(encoding='utf-8'))}


def progressions(lore):
    """Progression id -> [(level, value), …] for the linear curves."""
    text = (lore / 'progressions.xml').read_text(encoding='utf-8')
    aus = {}
    for block in re.finditer(r'<linearInterpolationProgression identifier="(\d+)"[^>]*>(.*?)</linearInterpolationProgression>',
                             text, re.S):
        punkte = [(float(x), float(y)) for x, y in
                  re.findall(r'<point x="([-\d.]+)" y="([-\d.]+)"', block.group(2))]
        if punkte:
            aus[block.group(1)] = punkte
    return aus


def wert_kurve(kurve, level):
    """Linear interpolation; outside the points the nearest end holds."""
    if not kurve:
        return None
    if level <= kurve[0][0]:
        wert = kurve[0][1]
    elif level >= kurve[-1][0]:
        wert = kurve[-1][1]
    else:
        wert = kurve[-1][1]
        for (x1, y1), (x2, y2) in zip(kurve, kurve[1:]):
            if x1 <= level <= x2:
                spanne = x2 - x1 or 1
                wert = y1 + (y2 - y1) * (level - x1) / spanne
                break
    return int(round(wert))


def items(lore, kurven):
    """Item id (hex) -> level and its stat bonuses."""
    aus = {}
    for block in re.finditer(r'<item key="(\d+)"([^>]*)>(.*?)</item>',
                             (lore / 'items.xml').read_text(encoding='utf-8'), re.S):
        innen = block.group(3)
        if '<stat ' not in innen:
            continue
        level = re.search(r'level="(\d+)"', block.group(2))
        stufe = int(level.group(1)) if level else 0
        werte = []
        for name, scaling in re.findall(r'<stat name="([A-Z_0-9]+)" scaling="(\d+)"', innen):
            zahl = wert_kurve(kurven.get(scaling), stufe) if stufe else None
            werte.append([name, zahl])
        if not werte:
            continue
        kennung = format(int(block.group(1)), '08X')
        aus[kennung] = {'l': stufe, 's': werte}
    return aus


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--lore', type=Path, default=DEFAULT_LORE, required=DEFAULT_LORE is None)
    parser.add_argument('--output', type=Path, required=True)
    optionen = parser.parse_args()

    ids = stat_ids(optionen.lore)
    kurven = progressions(optionen.lore)
    eintraege = items(optionen.lore, kurven)
    texte = {}
    for sprache in SPRACHEN:
        namen = stat_labels(optionen.lore, sprache)
        texte[sprache] = {key: namen.get(kennung) for key, kennung in ids.items() if namen.get(kennung)}

    daten = {
        'items': eintraege,
        'labels': texte,
        'manifest': {
            'created_utc': datetime.now(timezone.utc).isoformat(timespec='milliseconds'),
            'items_with_stats': len(eintraege),
            'stat_keys': len(ids),
            'source': 'DAT-derived lore files (items.xml, stats.xml, progressions.xml, labels)',
        },
    }
    optionen.output.mkdir(parents=True, exist_ok=True)
    (optionen.output / 'items-stats.json').write_text(
        json.dumps(daten, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print('%d Gegenstände mit Boni, %d Stat-Schlüssel -> %s'
          % (len(eintraege), len(ids), optionen.output / 'items-stats.json'))


if __name__ == '__main__':
    main()
