"""Decode the client's property sets, the layer above the DAT container.

A WState record carries properties by numeric id; the master property at
`0x34000000` maps those ids to names and types, and each value is stored in the
format its type dictates. This is a port of the decompiled
`DBPropertiesLoader`/`PropertyUtils`/`PropertyDefinitionsLoader` of
`delta-lotro-dat-utils` (Apache 2.0, Damien Morcellet); see `NOTICE`.

Only reading: nothing here writes to an archive.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

PROPERTY_REGISTRY_ID = 0x34000000
DBPROPERTIES_OFFSET = 0x09000000

STRING = 1
STRING_TOKEN = 2
WAVE_FORM = 3
TIMESTAMP = 4
TRI_STATE = 5
VECTOR = 6
INSTANCE_ID = 7
ENUM_MAPPER = 8
FLOAT = 9
PROPERTY_ID = 10
STRUCT = 11
ARRAY = 12
STRING_INFO = 13
BITFIELD_64 = 14
INT = 15
COLOR = 16
POSITION = 17
BIT_FIELD32 = 18
LONG64 = 19
DATA_FILE = 20
BOOLEAN = 21
BIT_FIELD = 22

TYPE_NAMES = {
    STRING: 'String', STRING_TOKEN: 'String Token', WAVE_FORM: 'Wave Form',
    TIMESTAMP: 'Timestamp', TRI_STATE: 'TriState', VECTOR: 'Vector',
    INSTANCE_ID: 'InstanceID', ENUM_MAPPER: 'Enum Mapper', FLOAT: 'Float',
    PROPERTY_ID: 'Property ID', STRUCT: 'Struct', ARRAY: 'Array',
    STRING_INFO: 'String Info', BITFIELD_64: 'Bit Field 64bits', INT: 'Int',
    COLOR: 'Color', POSITION: 'Position', BIT_FIELD32: 'Bit Field 32bits',
    LONG64: 'Long 64bits', DATA_FILE: 'Data File ID', BOOLEAN: 'boolean',
    BIT_FIELD: 'Bit Field',
}


class Double(float):
    """A value that came from a 64-bit field; it must not be narrowed to float32."""


class Reader:
    """Positioned reads over a byte buffer, in the client's own encodings."""
    __slots__ = ('data', 'pos')

    def __init__(self, data: bytes, pos: int = 0):
        self.data = data
        self.pos = pos

    def take(self, count: int) -> bytes:
        end = self.pos + count
        if end > len(self.data):
            raise ValueError('Read past end of buffer: %d + %d > %d'
                             % (self.pos, count, len(self.data)))
        chunk = self.data[self.pos:end]
        self.pos = end
        return chunk

    def skip(self, count: int):
        self.pos += count

    @property
    def remaining(self) -> int:
        return len(self.data) - self.pos

    def u8(self) -> int:
        return self.take(1)[0]

    def u16(self) -> int:
        return struct.unpack('<H', self.take(2))[0]

    def u32(self) -> int:
        return struct.unpack('<I', self.take(4))[0]

    def u64(self) -> int:
        return struct.unpack('<Q', self.take(8))[0]

    def i64(self) -> int:
        return struct.unpack('<q', self.take(8))[0]

    def f32(self) -> float:
        return struct.unpack('<f', self.take(4))[0]

    def f64(self) -> float:
        return struct.unpack('<d', self.take(8))[0]

    def vle(self) -> int:
        a = self.u8()
        if a == 0xE0:
            return self.u32()
        if a & 0x80 == 0:
            return a
        b = self.u8()
        if a & 0x40 == 0:
            return b | ((a & 0x7F) << 8)
        c = self.u16()
        return ((a & 0x3F) << 24) | (b << 16) | c

    def tsize(self) -> int:
        self.u8()
        return self.vle()

    def pascal(self) -> str:
        return self.take(self.vle()).decode('latin-1')

    def utf16(self) -> str:
        length = self.vle()
        return self.take(length * 2).decode('utf-16-le')

    def boolean(self) -> bool:
        value = self.u8()
        if value not in (0, 1):
            raise ValueError('Invalid boolean value: %d' % value)
        return bool(value)


@dataclass(frozen=True)
class PropertyDefinition:
    id: int
    name: str
    type: int = 0
    data: int = 0


@dataclass
class PropertyValue:
    definition: PropertyDefinition
    value: object
    complement: object = None


class ArrayPropertyValue(PropertyValue):
    """An array property keeps its items, its values and its complements."""

    def __init__(self, definition: PropertyDefinition, items: list):
        super().__init__(definition,
                         [item.value if item is not None else None for item in items],
                         [item.complement if item is not None else None for item in items])
        self.items = items


class PropertiesSet:
    """Property name -> value, the shape the normaliser expects."""

    def __init__(self):
        self.values: dict[str, PropertyValue] = {}

    def add(self, value: PropertyValue | None):
        if value is not None:
            self.values[value.definition.name] = value

    def get(self, name: str):
        return self.values.get(name)

    def __len__(self):
        return len(self.values)

    def __contains__(self, name: str):
        return name in self.values


class PropertiesRegistry:
    def __init__(self):
        self.definitions: dict[int, PropertyDefinition] = {}

    def add(self, definition: PropertyDefinition):
        self.definitions[definition.id] = definition

    def get(self, property_id: int) -> PropertyDefinition | None:
        return self.definitions.get(property_id)

    def __len__(self):
        return len(self.definitions)


def load_registry(data: bytes) -> PropertiesRegistry:
    """Parse the master property (`0x34000000`) into id -> definition."""
    reader = Reader(data)
    did = reader.u32()
    reader.skip(8)
    if did != PROPERTY_REGISTRY_ID:
        raise ValueError('Unexpected registry id: 0x%08X' % did)

    registry = PropertiesRegistry()
    for _ in range(reader.tsize()):
        property_id = reader.u32()
        registry.add(PropertyDefinition(property_id, reader.pascal()))
    reader.skip(2)

    for _ in range(reader.tsize()):
        property_id = reader.u32()
        _read_definition(reader, property_id, registry)
    return registry


def _read_definition(reader: Reader, expected_id: int, registry: PropertiesRegistry):
    definition = registry.get(expected_id)
    if definition is None:
        raise ValueError('Definition %d is not in the name table' % expected_id)
    property_id = reader.u32()
    if property_id != expected_id:
        raise ValueError('Definition order: expected %d, got %d' % (expected_id, property_id))
    type_code = reader.u32()
    if not 1 <= type_code <= 22:
        raise ValueError('Property %d has type %d' % (property_id, type_code))
    reader.u32()              # group
    reader.u32()              # provider
    data_id = reader.u32()
    reader.u32()              # patch flags
    flags = (reader.u32() >> 8) & 0xFF
    if flags & 0x08:
        read_value(reader, type_code)      # default
    if flags & 0x10:
        read_value(reader, type_code)      # minimum
    if flags & 0x20:
        read_value(reader, type_code)      # maximum
    reader.f32()              # prediction timeout
    reader.u8()               # inheritance
    reader.u8()               # dat file type
    reader.u8()               # propagation
    reader.u8()               # caching
    reader.u8()
    for _ in range(reader.vle()):
        child = reader.u32()
        if reader.u32() != child:
            raise ValueError('Child property ids disagree for %d' % property_id)
    for _ in range(reader.u32()):
        reader.u32()          # required property
    if reader.u32() != 0:
        raise ValueError('Trailing count of %d is not zero' % property_id)
    definition = PropertyDefinition(definition.id, definition.name, type_code, data_id)
    registry.add(definition)


# -- values ----------------------------------------------------------------

def _signed32(value: int) -> int:
    """The client stores a signed int; Java prints -1, not 4294967295."""
    return value - 0x100000000 if value >= 0x80000000 else value


def read_value(reader: Reader, type_code: int):
    """One raw value of `type_code`, without its definition."""
    if type_code == STRING:
        return reader.pascal()
    if type_code == STRING_TOKEN:
        return _signed32(reader.u32())
    if type_code == WAVE_FORM:
        return _read_wave_form(reader)
    if type_code == TIMESTAMP:
        return Double(reader.f64())
    if type_code == TRI_STATE:
        return reader.u8()
    if type_code == VECTOR:
        return Vector(reader.f32(), reader.f32(), reader.f32())
    if type_code == INSTANCE_ID:
        return reader.i64()
    if type_code == ENUM_MAPPER:
        return _signed32(reader.u32())
    if type_code == FLOAT:
        return reader.f32()
    if type_code == PROPERTY_ID:
        return _signed32(reader.u32())
    if type_code == STRUCT:
        reader.u8()
        return reader.u8()
    if type_code == ARRAY:
        return reader.u32()
    if type_code == STRING_INFO:
        return read_string_info(reader)
    if type_code == BITFIELD_64:
        return reader.i64()
    if type_code == INT:
        return _signed32(reader.u32())
    if type_code == COLOR:
        return [reader.u8(), reader.u8(), reader.u8(), reader.u8()]
    if type_code == POSITION:
        return read_position(reader)
    if type_code == BIT_FIELD32:
        return _signed32(reader.u32())
    if type_code == LONG64:
        return reader.i64()
    if type_code == DATA_FILE:
        return _signed32(reader.u32())
    if type_code == BOOLEAN:
        return reader.u8()
    if type_code == BIT_FIELD:
        return _read_bit_field(reader)
    raise ValueError('Unmanaged property type: %d' % type_code)


def _read_wave_form(reader: Reader):
    """LIVE client: type 10 carries ten curves, type 1 a single float."""
    kind = reader.u32()
    if kind == 10:
        values = [reader.f32() for _ in range(10)]
        reader.f32()                      # extra float
        reader.boolean()
        for _ in range(reader.u32() * 2):
            reader.f32()
        return [kind, values]
    if kind == 1:
        return [kind, reader.f32()]
    if kind > 1:
        return [kind, [reader.f32() for _ in range(10)]]
    return [kind, None]


def _read_bit_field(reader: Reader) -> BitField:
    """An arbitrary-length bit field, kept as the set bit positions."""
    bits = reader.vle()
    set_bits = []
    for index in range(bits // 8 + (1 if bits % 8 else 0)):
        byte = reader.u8()
        for bit in range(8):
            position = index * 8 + bit
            if position >= bits:
                break
            if byte & (1 << bit):
                set_bits.append(position)
    return BitField(set_bits)


@dataclass
class StringInfo:
    literal: str | None = None
    token: int = 0
    data_id: int = 0
    variables: dict = field(default_factory=dict)


def read_string_info(reader: Reader) -> StringInfo:
    if reader.boolean():
        info = StringInfo(literal=reader.utf16())
    else:
        token = reader.u32()
        info = StringInfo(token=token, data_id=reader.u32())
    if reader.boolean():
        reader.pascal()                   # p1
        reader.pascal()                   # p2
        reader.pascal()                   # p3
        for _ in range(reader.vle()):
            data_type = reader.u8()
            if data_type not in (1, 2, 4):
                raise ValueError('StringInfo replacement datatype %d' % data_type)
            token = reader.u32()
            if data_type != 1 and reader.u8() != 1:
                raise ValueError('StringInfo replacement marker is not 1')
            if data_type == 4:
                info.variables[token] = reader.vle()
            elif data_type == 1:
                info.variables[token] = read_string_info(reader)
            else:
                info.variables[token] = reader.f32()
    else:
        if (reader.u8(), reader.u8()) != (1, 0):
            raise ValueError('Unexpected StringInfo remainder')
    return info


@dataclass
class Position:
    region: int = 1
    instance: int = 0
    cell: int = -1
    block_x: int = 0
    block_y: int = 0
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0


@dataclass
class Vector:
    x: float
    y: float
    z: float


@dataclass
class BitField:
    """An arbitrary-length bit field, as the set bit positions."""

    bits: list[int]


def read_position(reader: Reader) -> Position | None:
    flags = reader.u8()
    if flags == 0:
        return None
    position = Position()
    if flags & 0x01:
        position.region = reader.u8()
    if flags & 0x02:
        position.block_x = reader.u8()
        position.block_y = reader.u8()
    if flags & 0x04:
        position.instance = reader.u16()
    if flags & 0x08:
        position.cell = reader.u16()
    if flags & 0x10:
        position.x, position.y, position.z = reader.f32(), reader.f32(), reader.f32()
    if flags & 0x20:
        reader.f32(), reader.f32(), reader.f32(), reader.f32()
    return position


# -- property sets ---------------------------------------------------------

class PropertyDecoder:
    def __init__(self, registry: PropertiesRegistry):
        self.registry = registry

    def decode(self, data: bytes) -> PropertiesSet:
        """A property resource: the record id, then the properties."""
        reader = Reader(data)
        reader.u32()                       # record id
        return self._read_set(reader)

    def _read_set(self, reader: Reader) -> PropertiesSet:
        result = PropertiesSet()
        for _ in range(reader.tsize()):
            result.add(self._read_property(reader, True))
        return result

    def _read_property(self, reader: Reader, double_id: bool) -> PropertyValue | None:
        property_id = reader.u32()
        if property_id == 0:
            return None
        if double_id and reader.u32() != property_id:
            raise ValueError('Property id mismatch at %d' % property_id)
        return self._read_value(reader, property_id)

    def _read_value(self, reader: Reader, property_id: int) -> PropertyValue:
        definition = self.registry.get(property_id)
        if definition is None:
            raise ValueError('Property definition not found: %d' % property_id)
        raw = read_value(reader, definition.type)
        if definition.type == ARRAY:
            items = [self._read_property(reader, False) for _ in range(raw)]
            return ArrayPropertyValue(definition, items)
        if definition.type == STRUCT:
            nested = PropertiesSet()
            for _ in range(raw):
                nested.add(self._read_property(reader, True))
            return PropertyValue(definition, nested)
        if definition.type == STRING_INFO:
            return PropertyValue(definition, raw, raw)
        return PropertyValue(definition, raw)
