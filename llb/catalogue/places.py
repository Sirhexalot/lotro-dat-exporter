"""Which room a position stands in.

Every position of the client's geo export carries a landblock (region, block X,
block Y) and a cell. The client's landblock data names the area of every block
and a dungeon for some blocks and cells, so a position resolves to a room
("Thorin's Hall") or to a world area ("Hobbiton-Bywater") without guessing:

- ``landblocks.xml``: area and dungeon per block, dungeon per cell. The newest
  file wins - the repository checkout of LOTRO Companion is ahead of the copy in
  its application folder.
- ``geoAreas.xml`` + ``labels/<language>/geoAreas.xml``: region -> territory ->
  area, the way the client groups the world.
- ``dungeons.xml`` + ``labels/<language>/dungeons.xml``: interiors with their own
  name and their map picture ("Thorin's Hall", "Die Verlassene Herberge").

Placeholder names such as "Unexplored Territory" are dropped - they name nothing.

This is the place resolution of the website's ``tools/zonen.py``, moved into the
package for the neutral catalogue. Behaviour is identical. Two inputs are not
part of the neutral layer yet and therefore stay parameters, not fixed paths:

- ``maps_path``: the catalogue's map list (``daten/karten.json``) with map id,
  name and tier. Only names are matched, nothing about a place is invented.
- ``interiors_path``: the recorded crop boxes of the exported interior pictures
  (``daten/innenkarten.json``), so a pin lands on the cut-out.
"""
from __future__ import annotations

import html
import json
import re
import unicodedata
from pathlib import Path

from .game_maps import DEFAULT_LORE

# The neutral area hierarchy, written by `llb.catalogue.geo_areas`.
AREAS_FILE = (Path.home() / 'Developer' / 'Lotro' / 'lotro-data' / 'geo-areas.json')
from .names import clean_name

LANGUAGES = ('de', 'en', 'fr')

# Landblocks from the repository checkout of LOTRO Companion: newer than the copy
# in the application folder. The newer of the two files is used, so a refreshed
# checkout wins on its own. Overridable through the ``landblocks_repo``/``lore``
# arguments.
DEFAULT_LANDBLOCKS_REPO = (Path.home() / 'Developer' / 'Lotro' / 'companion'
                           / 'lotro-data' / 'lore' / 'landblocks.xml')

# Names the client uses where it has no real place name. They say nothing about
# where a vendor stands, so they behave like a missing name.
PLACEHOLDERS = {
    'unexplored territory', 'unerforschtes gebiet', 'territoire inexploré',
    'unknown', 'unbekannt', 'inconnu',
}

# The position export writes five decimals and the marker files the same; five
# decimals therefore match exactly, while a coarser key would merge two
# placements of the same NPC in different rooms.
PLACE_DECIMALS = 5

# Places the client ships in every installation but only the Bullroarer test
# server opens (geoAreas.xml / dungeons.xml; the names are identical in
# DE/EN/FR). Their NPCs and objects are developer and test content: the Eyes
# and Guard Tavern hands out endgame gear for test currencies. A catalogue of
# the live servers must not present them, so `enrich()` marks every place
# that resolves to one of these ids and the builders drop it. The tavern has
# one area of its own and two interior rooms on blocks of the surrounding area.
TEST_PLACES = {
    1879140598: 'Eyes and Guard Tavern (area)',
    1879087594: 'Eyes and Guard Tavern (room)',
    1879232927: 'Eyes and Guard Tavern (room)',
    1879063920: 'Test',
    1879224060: 'Mount Test Area',
}


def map_infos(maps_path) -> dict[tuple[int, str], tuple[int, int]]:
    """Client area name -> unique catalogue map id and its actual tier.

    The client's areas and the catalogue's maps are two worlds with their own
    ids. Names can differ by a leading article ("The North Downs" / "North
    Downs") or a parent prefix ("Rohan - Westemnet" / "Westemnet"). Try the
    exact name and tier first; relaxed matches are accepted only when unique.
    The returned tier is the map's, not the geo-area's.
    """
    if maps_path is None:
        return {}
    datei = Path(maps_path)
    if not datei.is_file():
        return {}
    karten = json.loads(datei.read_text(encoding='utf-8'))
    nach_name: dict[str, list[tuple[int, int]]] = {}
    exakt: dict[tuple[int, str], list[tuple[int, int]]] = {}
    artikel = ('the', 'les', 'la', 'le', 'die', 'der', 'das', 'el', 'il', 'lo', 'los', 'las')
    for karte in karten:
        name = fold(karte.get('name') or '')
        tier = int(karte.get('tier') or 0)
        wert = (int(karte['idx']), tier)
        if not name:
            continue
        nach_name.setdefault(name, []).append(wert)
        exakt.setdefault((tier, name), []).append(wert)
    aliases: dict[tuple[int, str], set[tuple[int, int]]] = {}
    for karte in karten:
        name = fold(karte.get('name') or '')
        tier = int(karte.get('tier') or 0)
        wert = (int(karte['idx']), tier)
        variants = {name}
        for art in artikel:
            if name and name.startswith(art) and len(name) > len(art) + 2:
                variants.add(name[len(art):])
            if name:
                variants.add(art + name)
        # The client names some Rohan areas as "Rohan - Westemnet", while
        # the map index uses only the territory name.
        variants.add('rohan' + name)
        variants.add('rohan' + 'the' + name)
        for variant in variants:
            if variant:
                aliases.setdefault((tier, variant), set()).add(wert)
    result = {}
    names = {name for _, name in aliases}
    for name in names:
        all_name = set().union(*(values for (candidate_tier, candidate_name), values in aliases.items()
                                 if candidate_name == name))
        for tier in range(1, 6):
            exact = exakt.get((tier, name), [])
            if len(exact) == 1:
                result[(tier, name)] = exact[0]
            elif not exact and len(all_name) == 1:
                result[(tier, name)] = next(iter(all_name))
    return result


def map_ids(maps_path) -> dict[tuple[int, str], int]:
    """Compatibility view of the unique map matches."""
    return {key: value[0] for key, value in map_infos(maps_path).items()}


def fold(text: str) -> str:
    """A name without case, accents or punctuation, for matching game and site."""
    text = unicodedata.normalize('NFKD', str(text or ''))
    text = ''.join(zeichen for zeichen in text if not unicodedata.combining(zeichen))
    return re.sub(r'[^a-z0-9]+', '', text.lower())


def zones(lore: Path = DEFAULT_LORE, maps_path=None, areas_path=None) -> dict[int, dict]:
    """Zone id -> ``{"kind": ..., "name": {...}, "chain": [{...}]}``.

    Only zones with a usable name are kept. The name is the one the client
    shows, without its second line: dungeon strings carry "Name\\nSubtitle"
    ("Dâr Lajad\\nThe Meeting-hall"), and the room is what a player looks for.

    `chain` names the way down from the region (region, then territory) for
    areas of the world; a dungeon has no ancestors in the client's data, so its
    chain stays empty and the page falls back to the recorded region.
    """
    lore = Path(lore)
    daten = json.loads((Path(areas_path) if areas_path else AREAS_FILE).read_text(
        encoding='utf-8'))
    arten: dict[int, str] = {}
    alle: dict[int, dict[str, str]] = {}
    eltern: dict[int, int | None] = {}
    for bucket, art in (('regions', None), ('territories', None),
                        ('areas', 'area'), ('dungeons', 'dungeon')):
        for ident, eintrag in daten[bucket].items():
            if art:
                arten[int(ident)] = art
            alle[int(ident)] = eintrag['name']
    for ident, eintrag in daten['areas'].items():
        eltern[int(ident)] = int(eintrag['territory']) if eintrag.get('territory') else None
    for ident, eintrag in daten['territories'].items():
        eltern[int(ident)] = int(eintrag['region']) if eintrag.get('region') else None
    namen: dict[int, dict[str, str]] = {ident: dict(texte)
                                        for ident, texte in alle.items()}

    karten = map_infos(maps_path)
    ergebnis: dict[int, dict] = {}
    for ident, art in arten.items():
        texte = {sprache: place_name(namen[ident].get(sprache, ''), sprache) for sprache in LANGUAGES}
        if not any(texte.values()):
            continue
        kette = []
        vater = eltern.get(ident)
        tiefe = 0
        while vater and tiefe < 3:
            vater_texte = {sprache: place_name((alle.get(vater) or {}).get(sprache, ''), sprache)
                           for sprache in LANGUAGES}
            if any(vater_texte.values()):
                stufe = 2 if tiefe == 0 else 1
                zuordnung = karten.get((stufe, fold(
                    (alle.get(vater) or {}).get('en') or '')))
                kette.insert(0, {'id': vater, 'tier': stufe,
                                 'name': vater_texte,
                                 'map': zuordnung[0] if zuordnung else None,
                                 'maptier': zuordnung[1] if zuordnung else None})
            vater = eltern.get(vater)
            tiefe += 1
        ergebnis[ident] = {'kind': art, 'name': texte, 'chain': kette}
    return ergebnis


def place_name(text: str, language: str) -> str:
    """One readable place name: first line, no client markup."""
    zeile = html.unescape(str(text or '')).replace('\r', '\n').split('\n')[0].strip()
    name = clean_name(zeile, language).strip()
    if name.lower() in PLACEHOLDERS or name.lower().startswith('tbd'):
        return ''
    return name


def interior_maps(lore: Path = DEFAULT_LORE, interiors_path=None,
                  uncropped: bool = False) -> dict[int, dict]:
    """Zone id -> the room's own picture: ``{"map": id, "picture": file, "west": …}``.

    A dungeon names its basemap (`dungeons.xml`), and `maps/maps/maps.xml` holds
    that basemap's image and frame. The picture is the resource the map macro
    serves (``<map id>.png``). Rooms without a basemap (or without a frame) are
    simply absent - no picture is invented.

    The exported pictures are cropped to their drawn part (recorded in
    ``interiors_path``); the frame is moved onto that cut-out, so a position
    still lands on the right spot. `uncropped` gives the client's original
    frame, for the exporter itself.
    """
    lore = Path(lore)
    basemap: dict[int, int] = {}
    for treffer in re.finditer(r'<dungeon id="(\d+)" name="([^"]*)" basemapId="(\d+)"',
                               (lore / 'dungeons.xml').read_text(encoding='utf-8')):
        basemap[int(treffer.group(1))] = int(treffer.group(3))
    if not basemap:
        return {}
    rahmen: dict[int, dict] = {}
    for treffer in re.finditer(r'<map id="(\d+)" name="([^"]*)" imageId="(\d+)">(.*?)</map>',
                               (lore / 'maps' / 'maps' / 'maps.xml').read_text(encoding='utf-8'),
                               re.S):
        koerper = treffer.group(4)
        tief = re.search(r'<min longitude="([-\d.]+)" latitude="([-\d.]+)"', koerper)
        hoch = re.search(r'<max longitude="([-\d.]+)" latitude="([-\d.]+)"', koerper)
        if not (tief and hoch):
            continue
        ident = int(treffer.group(1))
        rahmen[int(treffer.group(3))] = {
            'map': ident, 'picture': '%d.png' % ident, 'name': treffer.group(2),
            'west': float(tief.group(1)), 'south': float(tief.group(2)),
            'east': float(hoch.group(1)), 'north': float(hoch.group(2))}
    ergebnis: dict[int, dict] = {}
    for zone, bild in basemap.items():
        if bild in rahmen:
            ergebnis[zone] = dict(rahmen[bild], bild_id=bild)

    schnitte = {} if uncropped else crops(interiors_path)
    for karte in ergebnis.values():
        schnitt = schnitte.get(str(karte['map']))
        if schnitt:
            karte.update(crop_frame(karte, schnitt['original'], schnitt['crop']))
    return ergebnis


def crops(interiors_path) -> dict[str, dict]:
    """The recorded crop boxes of the exported interior pictures."""
    if interiors_path is None:
        return {}
    datei = Path(interiors_path)
    if not datei.is_file():
        return {}
    return json.loads(datei.read_text(encoding='utf-8'))


def crop_frame(karte: dict, original: list[int], box: list[int]) -> dict:
    """The part of the frame that the cropped picture shows."""
    breite, hoehe = original
    links, oben, weite, tiefe = box
    spanne_x = karte['east'] - karte['west']
    spanne_y = karte['north'] - karte['south']
    return {
        'west': karte['west'] + links / breite * spanne_x,
        'east': karte['west'] + (links + weite) / breite * spanne_x,
        'north': karte['north'] - oben / hoehe * spanne_y,
        'south': karte['north'] - (oben + tiefe) / hoehe * spanne_y,
    }


def contains(karte: dict, lat: float, lon: float) -> bool:
    """Does this frame hold the position?"""
    return (karte['south'] <= lat <= karte['north']
            and karte['west'] <= lon <= karte['east'])


def pin(karte: dict, lat: float, lon: float) -> tuple[float, float]:
    """Position inside the picture, in percent from the left and the top."""
    breite = karte['east'] - karte['west']
    hoehe = karte['north'] - karte['south']
    if not (breite > 0 and hoehe > 0):
        return 50.0, 50.0
    x = (lon - karte['west']) / breite * 100
    y = (karte['north'] - lat) / hoehe * 100
    return round(min(100.0, max(0.0, x)), 1), round(min(100.0, max(0.0, y)), 1)


def landblock_file(lore: Path = DEFAULT_LORE, repo_path=None) -> Path | None:
    """The newest landblock file: the Companion checkout beats its app folder."""
    kandidaten = [pfad for pfad in (repo_path, Path(lore) / 'landblocks.xml')
                  if pfad is not None and Path(pfad).is_file()]
    if not kandidaten:
        return None
    return max(kandidaten, key=lambda pfad: Path(pfad).stat().st_mtime)


_BLOCKS: dict[tuple, dict] = {}

DEFAULT_DATA = Path.home() / 'Developer' / 'Lotro' / 'lotro-data'


def blocks(lore: Path = DEFAULT_LORE, repo_path=None,
           data_root: Path | None = None) -> dict[tuple[int, int, int], dict]:
    """(region, blockX, blockY) -> area, dungeon and the dungeons of its cells.

    Area and block room come from the neutral landblock tables; the per-cell
    rooms are not exported yet and stay empty.
    """
    if _BLOCKS.get('_key') == 'neutral':
        return _BLOCKS['map']
    root = Path(data_root) if data_root else DEFAULT_DATA
    areas = json.loads((root / 'landblock-areas.json').read_text(encoding='utf-8'))['regions']
    rooms = json.loads((root / 'landblock-rooms.json').read_text(encoding='utf-8'))['regions']
    bloecke_: dict[tuple[int, int, int], dict] = {}
    for region, region_blocks in areas.items():
        for key, area in region_blocks.items():
            block_x, block_y = (int(part) for part in key.split(','))
            room = rooms.get(region, {}).get(key) or {}
            area_id = int(area or 0)
            dungeon_id = int(room.get('dungeon') or 0)
            if not area_id and not dungeon_id:
                continue
            bloecke_[(int(region), block_x, block_y)] = {
                'area': area_id,
                'dungeon': dungeon_id,
                'zellen': {int(index): int(value)
                           for index, value in (room.get('cells') or {}).items()},
            }
    _BLOCKS.clear()
    _BLOCKS.update({'_key': 'neutral', 'map': bloecke_})
    return bloecke_


def area_and_dungeon(block: dict | None, cell: int) -> tuple[int, int]:
    """(area id, dungeon id) of a position inside its landblock.

    A cell names its own dungeon where the client knows one; otherwise the block
    does. The area names the piece of world the block belongs to - also for a
    room ("Southern Barrow-downs" for the tombs in it).
    """
    if not block:
        return 0, 0
    return block['area'], block['zellen'].get(int(cell)) or block['dungeon'] or 0


def enrich(places, lore: Path = DEFAULT_LORE, maps_path=None, interiors_path=None,
           landblocks_repo=None) -> None:
    """Write the landblock place onto place dicts that carry a ``block``.

    The room or area as ``ort`` (DE/EN/FR), the chain above it as ``kette`` and,
    where the room's picture frame holds the point, ``bild`` with the pin. Places
    without a landblock stay untouched.
    """
    ziele = [(did, *place['block']) for did, place in places
             if place.get('block') and len(place['block']) == 4]
    if not ziele:
        return
    namen = zones(lore, maps_path)
    treffer = area_targets(ziele, lore=lore, landblocks_repo=landblocks_repo)
    bilder = interior_maps(lore, interiors_path)
    for did, place in places:
        block = place.get('block')
        if not block or len(block) != 4:
            continue
        area, dungeon = treffer.get((did, *block), (0, 0))
        if area in TEST_PLACES or dungeon in TEST_PLACES:
            # Test hub: the builder drops this place, so it gets no name, map
            # or pin that another reader could pick up.
            place['testort'] = True
            continue
        if dungeon and dungeon in namen:
            place['ort'] = namen[dungeon]['name']
            # A room is not on a world map, whatever frame its coordinates
            # happen to fall into: the client's landblock says "inside".
            place['map'] = None
            place.pop('quest', None)
            # Some builders had already matched the same coordinates to a
            # broad landscape frame; that assignment is not valid indoors.
            for key in ('region', 'area', 'x', 'y'):
                place.pop(key, None)
        elif area and area in namen:
            place['ort'] = namen[area]['name']
        eintrag = namen.get(area) if area else None
        if eintrag and eintrag.get('chain'):
            place['kette'] = [{'id': teil['id'], 'tier': teil['tier'],
                               'name': teil['name'], 'map': teil.get('map'),
                               'maptier': teil.get('maptier')}
                              for teil in eintrag['chain']]
        karte = bilder.get(dungeon) if dungeon else None
        if karte and contains(karte, place['lat'], place['lon']):
            place['bild'] = karte['picture']
            place['pin_x'], place['pin_y'] = pin(karte, place['lat'], place['lon'])


def area_targets(ziele, lore: Path = DEFAULT_LORE, landblocks_repo=None) -> dict[tuple, tuple[int, int]]:
    """Position -> (area id, dungeon id) from the landblocks.

    ``ziele`` holds ``(did, region, blockX, blockY, cell)``. A position whose
    landblock is missing stays out - it has no evidenced place.
    """
    karte = blocks(lore, landblocks_repo)
    if not karte:
        return {}
    ergebnis: dict[tuple, tuple[int, int]] = {}
    for ziel in ziele:
        did, region, bx, by, cell = ziel
        block = karte.get((int(region), int(bx), int(by)))
        if block is None:
            continue
        ergebnis[(int(did), int(region), int(bx), int(by), int(cell))] = area_and_dungeon(block, cell)
    return ergebnis
