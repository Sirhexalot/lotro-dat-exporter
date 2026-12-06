"""UI layout records (the client's window definitions).

A UI layout (`0x22000041` is the main one) is a tree of elements: identity,
relative bounds, a property set, typed UI data, state data and children. The
map window lives in this tree, and its elements carry the geometry of every
map: scale, block and pixel offsets, image id, name and the child elements that
become the map links.

Only reading is implemented; the typed UI data is skipped by its length, which
is what keeps the element tree in sync.
"""
from dataclasses import dataclass, field

from .properties import PropertiesSet, Reader


@dataclass
class Element:
    ident: int
    bounds: tuple[int, int, int, int]        # x, y, width, height
    properties: PropertiesSet
    type_id: int = 0
    base_element_id: int = 0
    base_layout_id: int = 0
    children: list['Element'] = field(default_factory=list)


def read_layout(data: bytes, decoder, expected_id: int | None = None) -> list[Element]:
    reader = Reader(data)
    identifier = reader.u32()
    if expected_id is not None and identifier != expected_id:
        raise ValueError('UI layout %#x, expected %#x' % (identifier, expected_id))
    reader.u32()                             # version
    reader.u32()
    count = reader.tsize()
    return [_read_element(reader, decoder) for _ in range(count)]


def _read_element(reader: Reader, decoder) -> Element:
    ident = reader.u32()
    if reader.u32() != 0:
        raise ValueError('unexpected UI element marker')
    reader.u8()
    bounds = tuple(reader.u32() for _ in range(4))
    reader.u32()                             # unknown
    reader.boolean()
    properties = decoder._read_set(reader)
    for _ in range(reader.u8()):
        _read_data(reader)
    reader.u32()                             # unknown
    reader.u32()                             # unknown
    type_id = reader.u32()
    base_element_id = reader.u32()
    base_layout_id = reader.u32()
    reader.u32()                             # unknown
    for _ in range(4):
        reader.u32()                         # margins
    for _ in range(reader.tsize()):
        _read_state(reader, decoder)
    element = Element(ident=ident, bounds=bounds, properties=properties,
                      type_id=type_id, base_element_id=base_element_id,
                      base_layout_id=base_layout_id)
    element.children = [_read_element(reader, decoder) for _ in range(reader.tsize())]
    return element


def _read_state(reader: Reader, decoder) -> None:
    reader.u32()                             # state id
    reader.u32()
    reader.u32()
    reader.skip(18)
    decoder._read_set(reader)
    for _ in range(reader.u8()):
        _read_data(reader)


def _read_data(reader: Reader) -> None:
    kind = reader.u32()
    reader.u32()
    if kind == 1:
        reader.u32()
        reader.pascal()
        reader.u32()
    elif kind == 4:
        reader.u32()
        reader.u32()
        reader.pascal()
    elif kind == 5:
        reader.u32()
        reader.f32()
    elif kind == 6:
        reader.f32()
        reader.f32()
        reader.f32()
    elif kind == 8:
        reader.f32()
        reader.u32()
        reader.boolean()
        for _ in range(reader.u32()):
            reader.u32()
    elif kind in (9, 10):
        for _ in range(3):
            reader.u32()
    elif kind == 11:
        reader.u32()
    elif kind == 12:
        reader.u32()
        reader.f32()
    elif kind == 13:
        reader.f32()
        reader.f32()
    else:
        raise ValueError('unsupported UI data type %d' % kind)
