#!/usr/bin/env python3

import _path  # noqa: F401  (repository root on sys.path)
"""Travel network from the client's lore data: stables, routes, travel skills.

Source: the DAT-derived lore files shipped with LOTRO Companion
(`app/data/lore/travels.xml`, `travelNPCs.xml`, `skills.xml` plus the
per-language label files). Nothing is guessed: names, costs, levels and
requirements come from the game data; the German/French names come from the
label files of the same build.

Output: one compact JSON per language in the website's `daten/` folder.

    python3 exporters/travel_export.py --lore "…/app/data/lore" --ziel ../../../lotro-log-book/daten
"""
import argparse
import json
import re
from pathlib import Path

SPRACHEN = ('de', 'en', 'fr')
SCHNELL = re.compile(r'\s*[-–]\s*(Swift Travel|Swift|Schnelle Reise|Schnell)$', re.I)
ZUSATZ = re.compile(r'\s*[-–]\s*(Schiffsreise|Boat|Trajet maritime)$', re.I)


def lies(pfad):
    return Path(pfad).read_text(encoding='utf-8')


def labels(lore, sprache, name):
    """id -> localised text; missing files are not an error (older builds)."""
    pfad = Path(lore) / 'labels' / sprache / (name + '.xml')
    if not pfad.is_file():
        return {}
    return {m.group(1): m.group(2) for m in re.finditer(
        r'<label key="(\d+)" value="([^"]*)"', lies(pfad))}


def ziele(text):
    """Every travel destination: id, English name, swift flag."""
    return {m.group(1): {'id': m.group(1), 'name': m.group(2), 'schnell': bool(m.group(3))}
            for m in re.finditer(r'<destination id="(\d+)" name="([^"]*)"( audit)?( swift="true")?/>', text)}


def knoten(text):
    """Stable nodes with their main location and the routes they sell."""
    aus = {}
    for block in re.finditer(r'<node id="(\d+)">(.*?)</node>', text, re.S):
        kid, inner = block.group(1), block.group(2)
        haupt = re.search(r'<mainLocation id="(\d+)" name="([^"]*)"', inner)
        orte = re.findall(r'<location id="(\d+)" name="([^"]*)"', inner)
        aus[kid] = {'id': kid, 'haupt': haupt.group(1) if haupt else None,
                    'orte': [{'id': i, 'name': n} for i, n in orte]}
    return aus


def strecken(text, ziel_map):
    """Routes grouped by node.

    The data splits a route in two places: inside the node it carries the price,
    outside it carries destination, mode, level, requirements and the segments.
    The route id joins both halves.
    """
    preise = {}
    for block in re.finditer(r'<node id="(\d+)">(.*?)</node>', text, re.S):
        kid, inner = block.group(1), block.group(2)
        for r in re.finditer(r'<route\b([^>]*?)/>', inner):
            attrs = dict(re.findall(r'(\w+)="([^"]*)"', r.group(1)))
            if 'id' in attrs:
                preise[attrs['id']] = (kid, int(attrs['cost']) if attrs.get('cost') else None)

    ohne_knoten = re.sub(r'<node id="\d+">.*?</node>', '', text, flags=re.S)
    ergebnis = {}
    for m in re.finditer(r'<route\b([^>]*)>(.*?)</route>', ohne_knoten, re.S):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        rid = attrs.get('id')
        if rid not in preise:
            continue
        kid, kosten = preise[rid]
        dauer = sum(float(a) for a in re.findall(r'delay="([\d.]+)"', m.group(2)) or [])
        ziel = attrs.get('destinationID')
        if not ziel:
            treffer = [z['id'] for z in ziel_map.values() if z['name'] == attrs.get('name', '')]
            ziel = treffer[0] if len(treffer) == 1 else None
        ergebnis.setdefault(kid, []).append({
            'ziel': ziel,
            'name': attrs.get('name', ''),
            'kosten': kosten,
            'stufe': int(attrs['minLevel']) if attrs.get('minLevel') else None,
            'quest': (attrs.get('requiredQuest') or '').split(';')[0] or None,
            'ruf': attrs.get('requiredFaction') or None,
            'art': attrs.get('mode') or None,
            'segmente': len(re.findall(r'<routeAction\b', m.group(2))),
            'dauer': round(dauer, 1) if dauer else None,
        })
    return ergebnis


def haefen(lore, sprache):
    """Stable-master positions, one per node (first NPC with a position)."""
    text = lies(Path(lore) / 'travelNPCs.xml')
    aus = {}
    for block in re.finditer(r'<travelNPC\b([^>]*)>(.*?)</travelNPC>', text, re.S):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', block.group(1)))
        pos = re.search(r'<position region="(\d+)" longitude="([-\d.]+)" latitude="([-\d.]+)"'
                        r'(?: zoneID="(\d+)")?', block.group(2))
        if not pos:
            continue
        kid = attrs.get('nodeId')
        if not kid or kid in aus:
            continue
        aus[kid] = {'lon': float(pos.group(2)), 'lat': float(pos.group(3)),
                    'zone': pos.group(4), 'npcs': [attrs.get('name')],
                    'entdeckt': attrs.get('mustBeDiscovered') != 'true',
                    'faktor': float(attrs.get('sellFactor') or 1.0)}
    return aus


def reise_skills(lore, sprache, stationen_en=None):
    """Travel skills (guides, musters, returns, milestones) with class and target."""
    text = lies(Path(lore) / 'skills.xml')
    namen = labels(lore, sprache, 'skills')
    englisch = labels(lore, 'en', 'skills')
    aus = []
    for m in re.finditer(r'<travelSkill identifier="(\d+)" name="([^"]*)"[^>]*>(.*?)</travelSkill>',
                         text, re.S):
        sid, name, body = m.groups()
        effekt = re.search(r'<effect id="(\d+)" name="([^"]*)"', body)
        ziel = None
        if effekt:
            ziel = re.sub(r'^.*?Travel to ', '', effekt.group(2))
        art = ('guide' if re.match(r'Guide ', englisch.get(sid, name)) else
               'muster' if re.match(r'Muster', englisch.get(sid, name)) else
               'milestone' if 'Milestone' in englisch.get(sid, name) else
               'return' if re.match(r'Return ', englisch.get(sid, name)) else 'other')
        knoten = None
        if ziel and stationen_en:
            knoten = stationen_en.get(ziel.strip().casefold())
        aus.append({'id': sid, 'n': namen.get(sid, englisch.get(sid, name)),
                    'en': englisch.get(sid, name), 'art': art, 'ziel': ziel,
                    'knoten': knoten,
                    'effekt': effekt.group(1) if effekt else None})
    return aus


def baue(lore, ziel_ordner):
    ziel_ordner = Path(ziel_ordner)
    ziel_ordner.mkdir(parents=True, exist_ok=True)
    text = lies(Path(lore) / 'travels.xml')
    ziel_map = ziele(text)
    knoten_map = knoten(text)
    strecken_map = strecken(text, ziel_map)
    positionen = haefen(lore, 'de')
    gebiete = labels(lore, 'de', 'geoAreas')

    # Destination ids belong to a station: the main location and every variant
    # (swift, boat) point at the same stable-master.
    ziel_zu_knoten = {}
    for kid, k in knoten_map.items():
        if k['haupt']:
            ziel_zu_knoten[k['haupt']] = kid
        for ort in k['orte']:
            ziel_zu_knoten[ort['id']] = kid

    # The data models the swift variant of a place as its own node at the same
    # spot. One stable in the game, so merge them: the player sees one station
    # with fast and slow routes.
    gruppen = {}
    for kid, pos in positionen.items():
        gruppen.setdefault((round(pos['lon'], 2), round(pos['lat'], 2)), []).append(kid)
    vertreter = {}
    for ids in gruppen.values():
        ziel_id = sorted(ids)[0]
        for i in ids:
            vertreter[i] = ziel_id

    # A second pass: the same place sometimes appears under a suffixed name at a
    # slightly different spot ("Bockland" and "Bockland - Schiffsreise"). Merge by
    # base name when the points are close, so the map does not show twins.
    anker = {}
    for kid, k in knoten_map.items():
        pos = positionen.get(kid)
        if not pos:
            continue
        basis = SCHNELL.sub('', ZUSATZ.sub('', k.get('name') or '')).strip().casefold()
        for anderer, (lon, lat) in anker.items():
            if anderer[0] == basis and abs(lon - pos['lon']) <= 0.5 and abs(lat - pos['lat']) <= 0.5:
                vertreter[vertreter[kid]] = anderer[1]
                break
        else:
            anker[(basis, vertreter[kid])] = (pos['lon'], pos['lat'])

    zusammenfassung = {}
    englische_namen = labels(lore, 'en', 'travelsWeb')
    englische_stationen = {}
    for kid, k in knoten_map.items():
        if kid not in positionen:
            continue
        name = englische_namen.get(k['haupt'] or kid) or k['haupt']
        englische_stationen[name.casefold()] = vertreter[kid]
    for sprache in SPRACHEN:
        namen = labels(lore, sprache, 'travelsWeb')
        skill_namen = labels(lore, sprache, 'skills')
        stationen = {}
        for kid, k in knoten_map.items():
            pos = positionen.get(kid)
            if not pos:
                continue
            merged = vertreter[kid]
            name = namen.get(k['haupt'] or kid) or k['haupt']
            eintrag = stationen.setdefault(merged, {
                'id': merged, 'n': name, 'lon': pos['lon'], 'lat': pos['lat'],
                'zone': pos['zone'], 'gebiet': gebiete.get(pos['zone'] or '', ''),
                'entdeckt': pos['entdeckt'], 'rabatt': pos['faktor'],
                'npcs': list(pos['npcs']), 'knoten': []})
            eintrag['knoten'].append(kid)
            if SCHNELL.search(eintrag['n'] or '') and not SCHNELL.search(name or ''):
                eintrag['n'] = name
            # A station whose only label is the swift variant keeps the plain name.
            eintrag['n'] = SCHNELL.sub('', eintrag['n'] or '') or eintrag['n']
        strecken_liste = []
        gesehen = set()
        for kid, liste in strecken_map.items():
            if kid not in positionen:
                continue
            von = vertreter[kid]
            for s in liste:
                if not s['ziel']:
                    continue
                ziel_knoten = ziel_zu_knoten.get(s['ziel'])
                if not ziel_knoten or ziel_knoten not in positionen:
                    continue          # a destination without a place on the map
                nach = vertreter[ziel_knoten]
                if nach == von:
                    continue
                schnell = bool(ziel_map[s['ziel']]['schnell']) or bool(SCHNELL.search(s['name'] or ''))
                schluessel = (von, nach, schnell)
                if schluessel in gesehen:
                    continue
                gesehen.add(schluessel)
                ziel_name = stationen[nach]['n'] if nach in stationen else SCHNELL.sub('', s['name'] or '')
                strecken_liste.append({
                    'von': von,
                    'nach': nach,
                    'n': ziel_name,
                    'schnell': schnell,
                    'kosten': s['kosten'],
                    'stufe': s['stufe'],
                    'quest': s['quest'],
                    'ruf': s['ruf'],
                    'art': s['art'],
                    'dauer': s['dauer'],
                })
        skills = []
        for sk in reise_skills(lore, sprache, englische_stationen):
            skills.append({'id': sk['id'], 'n': skill_namen.get(sk['id'], sk['n']),
                           'art': sk['art'], 'ziel': sk['ziel'], 'knoten': sk['knoten']})
        # A dock only sells boat trips; for "where is the next stable" that matters.
        for ort in stationen.values():
            arten = {s['art'] for s in strecken_liste if s['von'] == ort['id']}
            ort['wasser'] = bool(arten) and arten <= {'BOAT'}
        knoten_liste = sorted(stationen.values(), key=lambda k: k['n'])
        daten = {'sprache': sprache,
                 'knoten': knoten_liste,
                 'strecken': strecken_liste,
                 'skills': skills}
        (ziel_ordner / ('reise-%s.json' % sprache)).write_text(
            json.dumps(daten, ensure_ascii=False, separators=(',', ':')), encoding='utf-8', newline='\n')
        zusammenfassung[sprache] = {'knoten': len(knoten_liste), 'strecken': len(strecken_liste),
                                    'skills': len(skills),
                                    'schnell': sum(1 for s in strecken_liste if s['schnell']),
                                    'mit_preis': sum(1 for s in strecken_liste if s['kosten'])}
    return zusammenfassung


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--lore', required=True, help='…/LOTRO Companion/app/data/lore')
    parser.add_argument('--ziel', required=True, help='folder for reise-<lang>.json')
    args = parser.parse_args()
    for sprache, zahlen in baue(args.lore, args.ziel).items():
        print(sprache, zahlen)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
