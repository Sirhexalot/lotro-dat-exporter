"""Map definitions: the parchment-map tree, its frames and the map links.

The client keeps all of it in the main UI layout (`0x22000041`): the map window
element holds a property tree of maps (`UI_Map_AreaData`), each entry naming its
identifier (`UI_Map_ActiveElement`), name (`UI_Map_MenuName`), image
(`UI_Map_MapImage`), scale and the block/pixel offsets its picture starts at.
The child UI elements of a map element become the links to other maps.

    python3 exporters/export_map_definitions.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --output ../lotro-data/map-definitions.json
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
import sys
from pathlib import Path

from llb.dat.archive import DatArchive
from llb.dat.javafmt import java_float32
from llb.dat.jsonout import _narrow
from llb.dat.properties import (DBPROPERTIES_OFFSET, PropertiesSet, Reader,
                                read_position, read_string_info)
from llb.dat.uilayout import Element, read_layout

from export_resource_markers import map_coordinates

MAP_WINDOW_ID = 268455092
LAYOUT_DID = 0x22000041
LANDBLOCK_SIZE = 160
LANGUAGES = ('de', 'en', 'fr')
# Companion's fixes so the hierarchy matches the client's own map menu.
DEEPING_COOMB = 1879277189
HELMS_DEEP = 268449767
WESTFOLD = 268449758
ERIADOR = 268437557


def as_text(value: float) -> float:
    """A float32 the way the client writes it, so the site parses the same double."""
    return float(java_float32(value))


def image_archives(client: Path) -> list[DatArchive]:
    """Archives that can hold map pictures: localised, surface and their aux parts."""
    names = ['client_local_English.dat', 'client_surface.dat']
    names += sorted(path.name for path in client.glob('client_surface_aux_*.datx'))
    names += sorted(path.name for path in client.glob('client_highres_aux_*.datx'))
    archives = []
    for name in names:
        path = client / name
        if path.is_file():
            try:
                archives.append(DatArchive(path).open())
            except Exception:
                continue
    return archives


def image_size(archives, image_id: int):
    """Width and height of a map picture, from the JPEG in the client data."""
    data = None
    for archive in archives:
        data = archive.read(image_id)
        if data:
            break
    if not data:
        return None
    start = data.find(b'\xff\xd8\xff')
    if start < 0:
        return None
    pos = start + 2
    while pos + 4 < len(data):
        if data[pos] != 0xFF:
            pos += 1
            continue
        marker = data[pos + 1]
        pos += 2
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            continue
        length = int.from_bytes(data[pos:pos + 2], 'big')
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                      0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            height = int.from_bytes(data[pos + 3:pos + 5], 'big')
            width = int.from_bytes(data[pos + 5:pos + 7], 'big')
            return width, height
        pos += length
    return None


def decode_position(x: float, y: float) -> tuple[float, float]:
    """The client's longitude/latitude for internal map coordinates."""
    return (_narrow(_narrow(_narrow(x) - _narrow(29360.0)) * _narrow(0.005)),
            _narrow(_narrow(_narrow(y) - _narrow(24880.0)) * _narrow(0.005)))


def origin(properties: PropertiesSet):
    """Top-left corner of a map in longitude/latitude, or None."""
    disabled = properties.get('UI_Map_QuestGuideDisabled')
    if disabled is not None and (disabled.value or 0) > 0:
        return None
    block_x = properties.get('UI_Map_BlockOffsetX')
    block_y = properties.get('UI_Map_BlockOffsetY')
    pixel_x = properties.get('UI_Map_PixelOffsetX')
    pixel_y = properties.get('UI_Map_PixelOffsetY')
    scale = properties.get('UI_Map_Scale')
    if None in (block_x, block_y, pixel_x, pixel_y, scale):
        return None
    scale = _narrow(float(scale.value))
    if scale == 0:
        return None
    internal_x = _narrow(_narrow((0 - pixel_x.value) / scale)
                         + _narrow(LANDBLOCK_SIZE * block_x.value))
    internal_y = _narrow(_narrow((pixel_y.value - 0) / scale)
                         + _narrow(LANDBLOCK_SIZE * block_y.value))
    return decode_position(internal_x, internal_y)


class ResourceRecords:
    """Properties stored as a resource record (u32 id, then a property set)."""

    def __init__(self, archives: list[DatArchive]):
        self.archives = archives
        self._cache: dict[int, PropertiesSet | None] = {}

    def get(self, ident: int, decoder) -> PropertiesSet | None:
        if ident in self._cache:
            return self._cache[ident]
        result = None
        for archive in self.archives:
            data = archive.read(ident)
            if data:
                reader = Reader(data)
                reader.u32()
                result = decoder._read_set(reader)
                break
        self._cache[ident] = result
        return result


class MapReader:
    def __init__(self, elements: list[Element], archives, context):
        self.by_id = {}
        for element in elements:
            self._index(element)
        self.archives = archives
        self.context = context

    def _index(self, element: Element):
        self.by_id[element.ident] = element
        for child in element.children:
            self._index(child)

    def names(self, properties: PropertiesSet) -> dict:
        value = properties.get('UI_Map_MenuName')
        info = value.complement if value is not None else None
        if info is None:
            return {}
        return {language: self.context.text_for(info, language)
                for language in LANGUAGES if self.context.text_for(info, language)}

    def child_map(self, element: Element):
        value = element.properties.get('UI_Map_Child_Map')
        if value is not None:
            return value.value
        base = element.base_element_id
        if not base or base == element.ident:
            return None
        element = self.by_id.get(base)
        return self.child_map(element) if element is not None else None

    def maps(self, properties: PropertiesSet, parent: int, out: list):
        ident = properties.get('UI_Map_ActiveElement')
        if ident is None:
            return
        ident = ident.value
        name = self.names(properties)
        image = properties.get('UI_Map_MapImage')
        scale = properties.get('UI_Map_Scale')
        region = properties.get('UI_Map_RegionID')
        geo = origin(properties)
        if geo is None:
            # Companion gives maps without a geo reference the image's pixel
            # space as their frame (the overviews use it that way).
            geo = (0.0, 0.0)
            factor = _narrow(1.0)
        else:
            factor = _narrow(_narrow(float(scale.value)) * _narrow(200.0))
        frame = None
        if image is not None:
            size = image_size(self.archives, image.value)
            if size is not None:
                west = as_text(geo[0])
                north = as_text(geo[1])
                east = as_text(_narrow(_narrow(west) + _narrow(_narrow(float(size[0])) / factor)))
                south = as_text(_narrow(_narrow(north) - _narrow(_narrow(float(size[1])) / factor)))
                frame = (as_text(factor), west, south, east, north, size[0], size[1])
        area_value = properties.get('UI_Map_AreaDIDs_Array')
        areas = [entry if isinstance(entry, int) else entry.value
                 for entry in (area_value.value if area_value is not None else [])]
        out.append({
            'id': ident,
            'name': name,
            'image': image.value if image is not None else 0,
            'region': region.value if region is not None else 0,
            'parent': parent,
            'factor': frame[0] if frame else None,
            'west': frame[1] if frame else None,
            'south': frame[2] if frame else None,
            'east': frame[3] if frame else None,
            'north': frame[4] if frame else None,
            'width': frame[5] if frame else 0,
            'height': frame[6] if frame else 0,
            'areas': areas,
        })
        sub = properties.get('UI_Map_AreaData_Array')
        if sub is not None:
            for entry in sub.value:
                self.maps(entry, ident, out)

    def links(self, maps: list) -> list:
        result = []
        known = {entry['id']: entry for entry in maps}
        for entry in maps:
            element = self.by_id.get(entry['id'])
            if element is None:
                continue
            for child in element.children:
                target = self.child_map(child)
                if target is None:
                    continue
                x = child.bounds[0] + 32
                y = child.bounds[1] + 32
                lon = _narrow(_narrow(entry['west']) + _narrow(_narrow(float(x)) / _narrow(entry['factor'])))
                lat = _narrow(_narrow(entry['north']) - _narrow(_narrow(float(y)) / _narrow(entry['factor'])))
                if not (entry['west'] <= lon <= entry['east']
                        and entry['south'] <= lat <= entry['north']):
                    continue
                if target not in known:
                    continue
                result.append([entry['id'], target, as_text(lon), as_text(lat)])
        result.sort()
        return result


def fix_maps(maps: list):
    helm = next((entry for entry in maps if entry['id'] == HELMS_DEEP), None)
    westfold = next((entry for entry in maps if entry['id'] == WESTFOLD), None)
    if helm is not None and westfold is not None and DEEPING_COOMB in helm['areas']:
        helm['areas'].remove(DEEPING_COOMB)
        westfold['areas'].append(DEEPING_COOMB)
    for entry in maps:
        if entry['id'] == ERIADOR:
            entry['areas'] = []


def interior_maps(client: Path, gebiete_path: Path, decoder) -> list:
    """Dungeon and interior basemaps with their frames."""
    from llb.dat.backend import source_for

    a = DatArchive(client / 'client_general.dat').open()
    b = DatArchive(client / 'client_gamelogic.dat').open()
    surface = image_archives(client)
    records = ResourceRecords([a, b])
    dungeons = json.loads(gebiete_path.read_text(encoding='utf-8'))['dungeons']
    result = []
    for entry in dungeons.values():
        ident = entry['id']
        data = b.read(ident + DBPROPERTIES_OFFSET)
        if not data:
            continue
        props = decoder.decode(data)
        map_data = props.get('Dungeon_MapData') if props else None
        if map_data is None:
            continue
        image_props = records.get(map_data.value, decoder)
        game_map = image_props.get('UI_Map_GameMap') if image_props else None
        if game_map is None:
            continue
        ui = game_map.value
        image = ui.get('UI_Map_MapImage')
        scale = ui.get('UI_Map_Scale')
        geo = origin(ui)
        if geo is None:
            geo = (0.0, 0.0)
            factor = _narrow(1.0)
        else:
            factor = _narrow(_narrow(float(scale.value)) * _narrow(200.0))
        size = image_size(surface + [a, b], image.value) if image is not None else None
        if size is None:
            continue
        west, north = as_text(geo[0]), as_text(geo[1])
        result.append({
            'id': ident,
            'name': entry['name'],
            'image': image.value,
            'region': 0,
            'parent': 0,
            'factor': as_text(factor),
            'west': west,
            'south': as_text(_narrow(_narrow(north) - _narrow(_narrow(float(size[1])) / factor))),
            'east': as_text(_narrow(_narrow(west) + _narrow(_narrow(float(size[0])) / factor))),
            'north': north,
            'width': size[0],
            'height': size[1],
        })
    a.close()
    b.close()
    for archive in surface:
        archive.close()
    result.sort(key=lambda entry: entry['id'])
    return result


def door_links(client: Path, maps: list, gebiete_path: Path, decoder,
               blocks) -> list:
    """Links that lead into a dungeon, from the client's map notes.

    A map note of type 1 names a source position, a destination and the zone the
    destination belongs to. The link target is that dungeon; a note whose
    destination is an area resolves to the map that holds the area. Only the
    dungeon links are kept here - the world-map links come from the UI layout.
    """
    gebiete = json.loads(gebiete_path.read_text(encoding='utf-8'))
    dungeons = gebiete['dungeons']
    dungeon_ids = {int(entry['id']) for entry in dungeons.values()}
    area_ids = {int(entry['id']) for entry in gebiete['areas'].values()}
    area_map = {}
    for entry in maps:
        for area in entry['areas']:
            area_map.setdefault(area, entry['id'])
    archive = DatArchive(client / 'client_general.dat').open()
    data = archive.read(0x0E000006)
    archives = [archive]
    for name in ('client_gamelogic.dat', 'client_local_English.dat'):
        path = client / name
        if path.is_file():
            archives.append(DatArchive(path).open())
    classes: dict[int, int] = {}

    def class_index(ident: int) -> int:
        if ident not in classes:
            value = 0
            for source in archives:
                record = source.read(ident)
                if record:
                    reader = Reader(record)
                    reader.u32()
                    value = reader.u32()
                    break
            classes[ident] = value
        return classes[ident]

    if data is None:
        for source in archives:
            source.close()
        return []
    reader = Reader(data)
    reader.u32()
    count = reader.u32()
    rows = {}
    loaded = 0
    while loaded < count and reader.remaining > 4:
        position = read_position(reader)
        area = reader.u32()
        dungeon = reader.u32()
        note = reader.u32()
        if position is None:
            reader.u8()
            continue
        content_layers = decoder._read_property(reader, False)
        read_string_info(reader)                       # display text
        reader.u32()                                   # icon
        reader.u32()                                   # level code
        note_type = reader.u64()
        reader.u8()                                    # padding
        destination = None
        destination_zone = 0
        if note_type == 1:
            destination = read_position(reader)
            destination_zone = reader.u32()
        reader.f32()
        reader.f32()
        reader.u32()
        decoder._read_set(reader)
        loaded += 1
        if note_type != 1 or destination is None:
            continue
        if class_index(note) not in (815, 1722):
            continue
        where = dungeon or area
        if where not in dungeon_ids and where not in area_ids:
            continue
        target = (destination_zone if destination_zone in dungeon_ids
                  else area_map.get(destination_zone))
        parent_zone = blocks.zone(destination)
        if parent_zone in dungeon_ids:
            target = parent_zone
        elif parent_zone in area_map:
            target = area_map[parent_zone]
        if target is None or target not in dungeon_ids:
            continue
        longitude, latitude = map_coordinates(position)
        to_longitude, to_latitude = map_coordinates(destination)
        # The client keeps several notes for one door (different sources and
        # construction stages). Companion collapses those per layer; the site
        # needs one entrance per place, so the rows stay as the client has them.
        key = (where, target, round(longitude, 6), round(latitude, 6),
               round(to_longitude, 6), round(to_latitude, 6))
        rows.setdefault(key, [where, target, as_text(longitude),
                              as_text(latitude)])
    for source in archives:
        source.close()
    return sorted(rows.values())


def build(client: Path, gebiete_path: Path, areas_path: Path) -> dict:
    from llb.dat.backend import source_for

    source = source_for(client, list(LANGUAGES))
    global TEXT
    TEXT = source.context
    archives = image_archives(client)
    data = archives[0].read(LAYOUT_DID)
    elements = read_layout(data, source.decoder, LAYOUT_DID)
    reader = MapReader(elements, archives, source.context)
    root = reader.by_id[MAP_WINDOW_ID]
    area_data = root.properties.get('UI_Map_AreaData')
    maps: list = []
    reader.maps(area_data.value, 0, maps)
    fix_maps(maps)
    links = reader.links(maps)
    for archive in archives:
        archive.close()
    interiors = interior_maps(client, gebiete_path, source.decoder)
    areas = json.loads(areas_path.read_text(encoding='utf-8'))['regions']
    from export_resource_markers import Blocks
    blocks = Blocks(client, source, areas)
    doors = door_links(client, maps, gebiete_path, source.decoder, blocks)
    return {
        'schema': 1,
        'kind': 'map-definitions',
        'count': len(maps),
        'maps': maps,
        'interiors': interiors,
        'links': links,
        'doors': doors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    root = Path.home() / 'Developer' / 'Lotro' / 'lotro-data'
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--gebiete', type=Path,
                        default=root / 'geo-areas.json')
    parser.add_argument('--areas', type=Path,
                        default=root / 'landblock-areas.json')
    parser.add_argument('--output', type=Path,
                        default=root / 'map-definitions.json')
    args = parser.parse_args()
    result = build(args.client, args.gebiete, args.areas)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(args.output)
    print('map definitions: %d maps, %d interiors, %d links, %d door links -> %s'
          % (result['count'], len(result['interiors']), len(result['links']),
             len(result['doors']), args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
