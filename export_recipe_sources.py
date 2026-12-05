#!/usr/bin/env python3
"""Where a recipe comes from: which vendor sells it, which barterer trades it.

The game links a recipe to its recipe scroll: the scroll is an item with the
property `RecipeItem_Recipe`. Vendors have sell lists (`VendorInventory_Items`,
class 1619), barterers have profiles (`Barter_ItemListArray`, class 1943). This
export walks those tables and writes one JSON with the sources per recipe.
Read-only; nothing is written into the client.

    python3 export_recipe_sources.py --client "<LOTRO>" --libraries "<jars>" \
        --recipes rezepte-2026-11-06 --output recipe-sources-2026-11-06

Not covered: the LOTRO Store, guild recipes and quests that grant a recipe
directly without a scroll.
"""
import argparse
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Companion lore folder; override with --lore or LOTRO_LORE.
LORE = Path(os.environ['LOTRO_LORE']) if os.environ.get('LOTRO_LORE') else None
JARS = ('delta-lotro-dat-utils', 'delta-common', 'delta-json', 'slf4j-api')
CHUNK = 5000


def attributes(text):
    return dict(re.findall(r'(\w+)="([^"]*)"', text))


def blocks(pfad, tag):
    text = pfad.read_text(errors='ignore')
    return re.findall(r'<%s\b([^>]*)>(.*?)</%s>' % (tag, tag), text, re.S)


def leser(client, libraries, ids, work):
    """Read DAT entries; unreadable ids are skipped, not fatal."""
    jars = []
    for stem in JARS:
        treffer = list(libraries.glob(stem + '-[0-9]*.jar'))
        if len(treffer) != 1:
            raise ValueError('Need exactly one version of %s in %s' % (stem, libraries))
        jars.append(str(treffer[0].resolve()))
    classpath = os.pathsep.join(jars)
    subprocess.run(['javac', '--release', '8', '-cp', classpath, '-d', str(work),
                    str(HERE / 'DatSourceReader.java')], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    rows = {}
    ids = sorted({int(i) for i in ids})
    for start in range(0, len(ids), CHUNK):
        teil = ids[start:start + CHUNK]
        pfad = work / 'ids.txt'
        pfad.write_text('\n'.join('%08X' % i for i in teil) + '\n', encoding='utf-8')
        ergebnis = subprocess.run(
            ['java', '-cp', str(work) + os.pathsep + classpath, 'DatSourceReader',
             str(client), 'de', str(pfad)],
            stdout=subprocess.PIPE, check=True)
        for line in ergebnis.stdout.decode('utf-8').splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get('error'):
                continue
            rows[row['id']] = row
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, required=True)
    parser.add_argument('--lore', type=Path, default=LORE, required=LORE is None)
    parser.add_argument('--recipes', type=Path, required=True, help='folder of an export_recipes.py run')
    parser.add_argument('--output', type=Path, required=True, help='Must not exist')
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Output directory already exists')
    args.output.mkdir(parents=True)

    haendler = []
    listen = set()
    for attrs, body in blocks(args.lore / 'vendors.xml', 'vendor'):
        info = attributes(attrs)
        ids = re.findall(r'sellListId="(\d+)"', body)
        listen.update(int(i) for i in ids)
        haendler.append((info, [int(i) for i in ids]))

    tauscher = []
    profile = set()
    for attrs, body in blocks(args.lore / 'barters.xml', 'barterer'):
        info = attributes(attrs)
        ids = re.findall(r'profileId="(\d+)"', body)
        profile.update(int(i) for i in ids)
        tauscher.append((info, [int(i) for i in ids]))

    with tempfile.TemporaryDirectory(prefix='lotro-recipes-') as tmp:
        work = Path(tmp)
        tabellen = leser(args.client, args.libraries, listen | profile, work)

        haendler_items = {}
        for info, ids in haendler:
            artikel = []
            for verkauf in ids:
                row = tabellen.get('%08X' % verkauf) or {}
                artikel.extend(i for i in (row.get('properties') or {}).get('VendorInventory_Items') or []
                               if isinstance(i, int))
            if artikel:
                haendler_items[info['id']] = (info, artikel)

        tausch_items = {}
        for info, ids in tauscher:
            artikel = []
            for profil in ids:
                row = tabellen.get('%08X' % profil) or {}
                for liste in (row.get('properties') or {}).get('Barter_ItemListArray') or []:
                    for teil in liste or []:
                        if isinstance(teil, dict) and isinstance(teil.get('Barter_Item'), int):
                            artikel.append(teil['Barter_Item'])
            if artikel:
                tausch_items[info['id']] = (info, artikel)

        kandidaten = set()
        for _, artikel in haendler_items.values():
            kandidaten.update(artikel)
        for _, artikel in tausch_items.values():
            kandidaten.update(artikel)

        schriftrollen = leser(args.client, args.libraries, kandidaten, work)

    rolle_zu_rezept = {}
    for ident, row in schriftrollen.items():
        rezept = (row.get('properties') or {}).get('RecipeItem_Recipe')
        if isinstance(rezept, int):
            rolle_zu_rezept[ident] = '%08X' % rezept

    quellen = {}

    def merke(art, info, artikel):
        for item in artikel:
            rezept = rolle_zu_rezept.get('%08X' % item)
            if not rezept:
                continue
            quellen.setdefault(rezept, []).append({
                'art': art, 'name': info.get('name', ''), 'titel': info.get('title', ''),
                'id': info['id'], 'gebiet': info.get('area', '')})

    for _, (info, artikel) in haendler_items.items():
        merke('haendler', info, artikel)
    for _, (info, artikel) in tausch_items.items():
        merke('tausch', info, artikel)

    for rezept in quellen:
        unique = {}
        for quelle in quellen[rezept]:
            unique[(quelle['art'], quelle['id'])] = quelle
        quellen[rezept] = sorted(unique.values(), key=lambda q: (q['art'], q['name']))

    rezepte = json.loads((args.recipes / 'recipes.json').read_text(encoding='utf-8'))
    namen = {}
    for rezept in (rezepte.get('recipes') or []):
        namen[rezept['id']] = (rezept.get('r') or [None])[0]

    (args.output / 'recipe-sources.json').write_text(json.dumps({
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'recipes_with_source': len(quellen),
        'sources': quellen,
    }, ensure_ascii=False), encoding='utf-8')
    (args.output / 'manifest.json').write_text(json.dumps({
        'vendors': len(haendler), 'barterers': len(tauscher),
        'sell_lists': len(listen), 'barter_profiles': len(profile),
        'candidate_items': len(kandidaten), 'recipe_scrolls': len(rolle_zu_rezept),
        'recipes_with_source': len(quellen),
    }, ensure_ascii=False, indent=1), encoding='utf-8')
    print('vendors %d, barterers %d, candidate items %d, scrolls %d, recipes with source %d'
          % (len(haendler), len(tauscher), len(kandidaten), len(rolle_zu_rezept), len(quellen)))


if __name__ == '__main__':
    main()
