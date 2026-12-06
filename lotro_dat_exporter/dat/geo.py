"""Decode the quest target location record (class 2461).

The record is one WState object graph whose outer instance holds a GeoData
object. That object is a fixed binary layout, ported from the decompiled
`QuestEventTargetLocationLoader` of `delta-lotro-dat-utils` (Apache 2.0, Damien
Morcellet); see `NOTICE`.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .jsonout import json_string, lon_lat
from .javafmt import java_float32
from .properties import Position, Reader, read_position

GEO_RECORD_ID = 0x70019558
GEO_CLASS_INDEX = 2479
GEO_ATTRIBUTE = '265454674'


@dataclass
class GeoItem:
    key: str
    key2: str
    did: int
    position: Position


@dataclass
class AchievableGeoData:
    achievable_id: int
    data: dict[int, dict[int, list[GeoItem]]] = field(default_factory=dict)

    def add(self, objective: int, condition: int, item: GeoItem):
        self.data.setdefault(objective, {}).setdefault(condition, []).append(item)

    @property
    def objectives(self) -> list[int]:
        return sorted(self.data)

    def conditions(self, objective: int) -> list[int]:
        return sorted(self.data.get(objective, {}))

    def items(self, objective: int, condition: int) -> list[GeoItem]:
        return self.data.get(objective, {}).get(condition, [])


def decode_geo_data(reader: Reader) -> list[AchievableGeoData]:
    _read_position_map(reader)
    _read_genus_map(reader)
    _read_content_layers(reader)
    return _read_quest_entries(reader)


def _read_position_map(reader: Reader):
    for _ in range(reader.tsize()):
        reader.u32()
        count = reader.u32()
        if count <= 0:
            continue
        for _ in range(count):
            read_position(reader)
            reader.u32()
            reader.u8()


def _read_genus_map(reader: Reader):
    if reader.u32() != 7:
        raise ValueError('Unexpected genus map marker')
    for _ in range(7):
        for _ in range(reader.tsize()):
            reader.u32()
            _read_u32_array(reader)


def _read_content_layers(reader: Reader):
    for _ in range(reader.tsize()):
        reader.u32()
        count = reader.u32()
        if count <= 0:
            continue
        for _ in range(count):
            read_position(reader)
            reader.u32()
            reader.u8()
            _read_u32_array(reader)


def _read_u32_array(reader: Reader) -> list[int]:
    return [reader.u32() for _ in range(reader.u32())]


def _read_quest_entries(reader: Reader) -> list[AchievableGeoData]:
    result = []
    for _ in range(reader.tsize()):
        achievable = AchievableGeoData(reader.u32())
        for _ in range(reader.tsize()):
            objective = reader.u32()
            conditions = reader.u32()
            for condition in range(conditions):
                for _ in range(reader.u32()):
                    item = _read_entry(reader)
                    if item is not None:
                        achievable.add(objective, condition, item)
        if achievable.data:
            result.append(achievable)
    return result


def _read_entry(reader: Reader) -> GeoItem | None:
    did = reader.u32()
    position = read_position(reader)
    reader.f32()                      # radius
    key = reader.pascal()
    for _ in range(reader.u32()):     # genus structs, not used
        flags = reader.u8()
        for bit in range(7):
            if flags & (1 << bit):
                reader.u32()
    key2 = reader.pascal()
    if position is None:
        return None
    return GeoItem(key, key2, did, position)


def locations_json(achievements: list[AchievableGeoData]) -> str:
    """The `QuestEventTargetLocations` payload, as the backend writes it."""
    points = []
    # The client sorts its achievements by id before walking them.
    for achievement in sorted(achievements, key=lambda item: item.achievable_id):
        for objective in achievement.objectives:
            for condition in achievement.conditions(objective):
                for item in achievement.items(objective, condition):
                    points.append(_point(achievement.achievable_id, objective,
                                         condition, item))
    return '{"QuestEventTargetLocations":[' + ','.join(points) + ']}'


def _point(achievable_id: int, objective: int, condition: int, item: GeoItem) -> str:
    return ('{"id":%s,"objective_index":%d,"condition_index":%d,"target_id":%s,'
            '"key":%s,"key2":%s,"position":%s}'
            % (json_string('%08X' % achievable_id), objective, condition,
               json_string('%08X' % (item.did & 0xFFFFFFFF)),
               'null' if item.key is None else json_string(item.key),
               'null' if item.key2 is None else json_string(item.key2),
               _position(item.position)))


def _position(position: Position) -> str:
    if position is None:
        return 'null'
    longitude, latitude = lon_lat(position)
    return ('{"region":%d,"instance":%d,"cell":%s,"block_x":%d,"block_y":%d,'
            '"local_x":%s,"local_y":%s,"local_z":%s,"longitude":%s,"latitude":%s,'
            '"conversion":"dat-utils getLonLat; map attribution not verified"}'
            % (position.region, position.instance,
               json_string('%08X' % (position.cell & 0xFFFFFFFF)),
               position.block_x, position.block_y,
               java_float32(position.x), java_float32(position.y),
               java_float32(position.z), java_float32(longitude),
               java_float32(latitude)))
