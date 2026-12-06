"""Decode WState records: the client's object graphs.

A WState record is not a property set. It carries a value table whose entries are
primitives, embedded DIDs or class instances, plus a class bundle that names the
attributes. The class definitions themselves live in the class library at
`0x56000000`.

Ported from the decompiled `WStateLoader`, `WLibInterface`, `WLibClassesLoader`
and `ClassInstance` of `delta-lotro-dat-utils` (Apache 2.0, Damien Morcellet);
see `NOTICE`.

Only reading. Attribute names are the client's hashes as decimal strings, the
same fallback the library uses when its string map has no entry.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

from .properties import Reader

CLASS_LIBRARY_ID = 0x56000000

CHUNK_MARKER = (-19131852) & 0xFFFFFFFF
CHUNK_CLASS_DEFS = 16
CHUNK_CLASS_VARS = 512
CHUNK_PARENTS_MAP = 1024

VALUE_TYPES = {
    1: 'reference',
    2: 'integer',
    3: 'float',
    130: 'long',
    131: 'signed_double',
    195: 'double',
}

MARKER_LONG_ID = 0x08000000
MARKER_DID = 0x20000000
MARKER_EMBEDDED = (0, 0x10000000)


@dataclass(frozen=True)
class Attribute:
    name: str
    index: int
    type: str


@dataclass
class ClassDefinition:
    index: int
    attributes: list[Attribute] = field(default_factory=list)

    @property
    def sorted_attributes(self) -> list[Attribute]:
        return sorted(self.attributes, key=lambda attribute: attribute.index)


class ClassesRegistry:
    def __init__(self):
        self.classes: dict[int, ClassDefinition] = {}

    def get(self, index: int) -> ClassDefinition | None:
        return self.classes.get(index)

    def __len__(self):
        return len(self.classes)


class ClassInstance:
    """Values are stored by the attribute's position in the sorted order.

    The client writes them in declaration order but addresses them by that
    position, which is what `getAttributeValue` uses.
    """

    def __init__(self, definition: ClassDefinition):
        self.definition = definition
        self.values: dict[int, object] = {}
        self.positions = {attribute.index: position for position, attribute
                          in enumerate(definition.sorted_attributes)}

    def set(self, attribute: Attribute, value):
        self.values[self.positions[attribute.index]] = value

    def get(self, name: str):
        for attribute in self.definition.attributes:
            if attribute.name == name:
                return self.values.get(self.positions[attribute.index])
        return None

    def get_index(self, index: int):
        return self.values.get(index)

    def __repr__(self):
        return 'ClassInstance(%d, %d values)' % (self.definition.index, len(self.values))


class WStateDataSet:
    def __init__(self):
        self.references: list[int] = []
        self.values: list[object] = []
        self.orphans: list[int] = []

    def value_for_reference(self, reference: int):
        try:
            return self.values[self.references.index(reference)]
        except ValueError:
            return None

    def value_for_orphan(self):
        return self.value_for_reference(self.orphans[0]) if self.orphans else None


# -- class library ---------------------------------------------------------

def load_classes_registry(data: bytes) -> ClassesRegistry:
    chunks = _read_chunks(data)
    registry = ClassesRegistry()
    if CHUNK_CLASS_DEFS not in chunks or CHUNK_CLASS_VARS not in chunks:
        return registry
    _load_class_defs(Reader(chunks[CHUNK_CLASS_DEFS]), registry)
    _load_class_vars(Reader(chunks[CHUNK_CLASS_VARS]), registry)
    return registry


def _read_chunks(data: bytes) -> dict[int, bytes]:
    reader = Reader(data)
    reader.u32()                      # library id
    stop_code = reader.u32()
    version = reader.u32()
    if version == 38:
        reader.u32()
    elif version == 36:
        reader.skip(16)
    chunks: dict[int, bytes] = {}
    if version in (30, 36, 38):
        while reader.remaining > 0:
            fourcc = reader.u32()
            if fourcc == CHUNK_MARKER:
                code = reader.u32()
                size = reader.u32()
                start = reader.pos
                chunks[code] = data[start:start + size]
                reader.skip(size)
            elif fourcc == stop_code:
                reader.skip(1)
            else:
                raise ValueError('Unexpected chunk marker 0x%08X' % fourcc)
    else:
        raise ValueError('Unsupported class library version: %d' % version)
    return chunks


def _load_class_defs(reader: Reader, registry: ClassesRegistry):
    for _ in range(reader.vle()):
        if not reader.boolean():
            continue
        index = reader.u16()
        definition = ClassDefinition(index)
        pairs = reader.u16()
        reader.u32()                  # raw size
        for _ in range(pairs):
            reader.u32()              # default value
            reader.u32()              # type code
        for _ in range(reader.vle()):
            reader.u16()              # reference type
        for _ in range(reader.vle()):
            reader.u32()              # offset
        for _ in range(reader.vle()):
            reader.u16()              # offset index
        registry.classes[index] = definition


def _load_class_vars(reader: Reader, registry: ClassesRegistry):
    for _ in range(reader.tsize()):
        index = reader.u32()
        definition = registry.get(index)
        if definition is None:
            raise ValueError('Class %d has no definition' % index)
        for _ in range(reader.tsize()):
            name = str(reader.u32())
            position = reader.u16()
            type_code = reader.u8()
            if type_code not in VALUE_TYPES:
                raise ValueError('Unknown value type %d in class %d' % (type_code, index))
            definition.attributes.append(Attribute(name, position, VALUE_TYPES[type_code]))


# -- records ---------------------------------------------------------------

def decode_wstate(data: bytes, registry: ClassesRegistry) -> WStateDataSet:
    reader = Reader(data)
    reader.u32()                      # record id
    reader.u32()                      # class definition index
    for _ in range(reader.tsize()):   # imports
        reader.u32()
        reader.u32()
        reader.u8()
    reader.vle()
    reader.vle()
    reader.boolean()

    chunk_size = reader.u32()
    chunk = Reader(reader.take(chunk_size))
    data_set = WStateDataSet()
    for _ in range(chunk.vle()):
        data_set.references.append(chunk.u32())

    for _ in range(chunk.u16()):      # class bundle, read and ignored
        chunk.u16()
        for _ in range(chunk.u16()):
            chunk.u32()
            chunk.u8()

    for _ in range(len(data_set.references)):
        data_set.values.append(_read_data_item(chunk, registry))

    if reader.boolean():
        _skip_links(reader)
    if reader.boolean():
        for _ in range(reader.tsize()):
            reader.u32()
            reader.u32()

    _resolve(data_set)
    return data_set


def _skip_links(reader: Reader):
    for _ in range(reader.u32()):
        reader.u8()
        reader.u32()
        reader.u32()
        reader.u32()
        for _ in range(reader.tsize()):
            reader.u32()
            reader.u32()
        reader.u8()


def _read_data_item(reader: Reader, registry: ClassesRegistry):
    marker = reader.u32()
    if marker == MARKER_LONG_ID:
        return struct.unpack('<q', reader.take(8))[0]
    if marker == MARKER_DID:
        return reader.u32()
    if marker in MARKER_EMBEDDED:
        return _read_embedded(reader, registry)
    raise ValueError('Unmanaged marker 0x%08X' % marker)


def _read_embedded(reader: Reader, registry: ClassesRegistry):
    index = reader.u16()
    definition = registry.get(index)
    if definition is None:
        loader = CLASS_LOADERS.get(index)
        if loader is None:
            raise ValueError('Class %d needs a loader' % index)
        return loader(reader)
    instance = ClassInstance(definition)
    for attribute in definition.attributes:
        instance.set(attribute, _read_value(reader, attribute.type))
    return instance


class Reference:
    """A map or list value that points into the value table."""

    def __init__(self, index: int):
        self.index = index

    def __repr__(self):
        return 'Reference(%d)' % self.index


def _load_aa_hash(reader: Reader, use_references: bool = False):
    count = reader.tsize()
    result = {}
    for _ in range(count):
        key = reader.u32()
        value = reader.u32()
        result[key] = Reference(value) if use_references else value
    return result


def _load_aa_hash_ref(reader: Reader):
    return _load_aa_hash(reader, True)


def _load_a_array(reader: Reader, use_references: bool = False):
    values = []
    for _ in range(reader.u32()):
        value = reader.u32()
        values.append(Reference(value) if use_references else value)
    return values


def _load_a_array_ref(reader: Reader):
    return _load_a_array(reader, True)


def _load_aa_multi_hash(reader: Reader, use_references: bool = False):
    result: dict[int, list] = {}
    for _ in range(reader.tsize()):
        key = reader.u32()
        value = reader.u32()
        result.setdefault(key, []).append(Reference(value) if use_references else value)
    return result


def _load_aa_multi_hash_ref(reader: Reader):
    return _load_aa_multi_hash(reader, True)


def _load_a_hash_set(reader: Reader):
    count = reader.u16()
    reader.u16()
    return {reader.u32() for _ in range(count)}


def _load_al_hash(reader: Reader):
    result = {}
    for _ in range(reader.tsize()):
        key = reader.u32()
        result[key] = reader.i64()
    return result


def _load_l_array(reader: Reader):
    return [reader.i64() for _ in range(reader.u32())]


def _load_l_hash_set(reader: Reader):
    count = reader.u16()
    reader.u16()
    return [reader.i64() for _ in range(count)]


def _load_lr_hash(reader: Reader, use_references: bool = False):
    result = {}
    for _ in range(reader.tsize()):
        key = reader.i64()
        value = reader.u32()
        result[key] = Reference(value) if use_references else value
    return result


def _load_lr_hash_ref(reader: Reader):
    return _load_lr_hash(reader, True)


def _load_la_multi_map(reader: Reader):
    result: dict[int, list] = {}
    for _ in range(reader.u32()):
        key = reader.i64()
        result.setdefault(key, []).append(reader.u32())
    return result


def _load_na_hash(reader: Reader):
    result = []
    for _ in range(reader.tsize()):
        reference = reader.u32()
        reader.u32()
        reader.boolean()
        result.append([Reference(reference), reader.u32()])
    return result


def _load_n_hash_set(reader: Reader):
    count = reader.u16()
    reader.u16()
    for _ in range(count):
        reader.u32()
        reader.u32()
        reader.u8()
    return []


def _load_nr_hash(reader: Reader):
    result = []
    for _ in range(reader.tsize()):
        first = reader.u32()
        middle = reader.u32()
        reader.boolean()
        last = reader.u32()
        result.append([Reference(first), middle, Reference(last)])
    return result


def _load_string(reader: Reader):
    return reader.utf16()


def _load_string_info(reader: Reader):
    from .properties import read_string_info
    return read_string_info(reader)


def _load_position(reader: Reader):
    from .properties import read_position
    return read_position(reader)


def _load_dynamic_bitset(reader: Reader):
    bits = reader.vle()
    reader.take(bits // 8 + (1 if bits % 8 else 0))
    return None


def _load_simple(reader: Reader, size: int):
    return reader.take(size)


def _load_geo(reader: Reader):
    from .geo import decode_geo_data
    return decode_geo_data(reader)


def _load_simple6(reader: Reader):
    return _load_simple(reader, 6)


def _load_simple49(reader: Reader):
    return _load_simple(reader, 49)


CLASS_LOADERS = {
    11: _load_aa_hash,
    35: _load_aa_hash_ref,
    13: _load_aa_multi_hash,
    37: _load_aa_multi_hash_ref,
    17: _load_a_array,
    25: _load_a_array,
    176: _load_a_array_ref,
    182: _load_a_array_ref,
    18: _load_a_hash_set,
    23: _load_al_hash,
    101: _load_la_multi_map,
    104: _load_l_array,
    105: _load_l_hash_set,
    97: _load_lr_hash,
    117: _load_lr_hash_ref,
    131: _load_na_hash,
    134: _load_n_hash_set,
    138: _load_nr_hash,
    160: _load_position,
    161: _load_position,
    199: _load_string_info,
    225: _load_string,
    57: _load_dynamic_bitset,
    1980: _load_simple6,
    1942: _load_simple49,
    2479: _load_geo,
}


@dataclass
class EmbeddedClass:
    """A class whose definition the library does not know; a loader must read it."""

    index: int
    offset: int


def _read_value(reader: Reader, value_type: str):
    if value_type == 'reference':
        return reader.u32()
    if value_type == 'integer':
        return reader.u32()
    if value_type == 'float':
        return reader.f32()
    if value_type in ('long', 'double', 'signed_double'):
        low = reader.u32()
        high = reader.u32()
        raw = (high << 32) | low
        if value_type == 'long':
            return struct.unpack('<q', struct.pack('<Q', raw))[0]
        return struct.unpack('<d', struct.pack('<Q', raw))[0]
    raise ValueError('Unsupported value type: %s' % value_type)


def _resolve(data_set: WStateDataSet):
    """Replace reference values with the values they point at."""
    used: set[int] = set()

    def target(reference: int):
        used.add(reference)
        return data_set.value_for_reference(reference)

    def walk(container):
        if isinstance(container, dict):
            items = list(container.items())
        elif isinstance(container, list):
            items = list(enumerate(container))
        else:
            return
        for key, item in items:
            if isinstance(item, Reference):
                resolved = target(item.index)
                if resolved is not None:
                    container[key] = resolved
            else:
                walk(item)

    for value in data_set.values:
        if isinstance(value, ClassInstance):
            for attribute in value.definition.attributes:
                if attribute.type != 'reference':
                    continue
                reference = value.values.get(value.positions[attribute.index])
                if isinstance(reference, int):
                    resolved = target(reference)
                    if resolved is not None:
                        value.values[value.positions[attribute.index]] = resolved
        else:
            walk(value)
    data_set.orphans = sorted(set(data_set.references) - used)
