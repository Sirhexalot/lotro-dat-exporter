"""Render decoded properties as JSON text, exactly as `raw.jsonl` is written.

`DatSourceReader.java` does not hand its values to a JSON library: it formats
numbers with `Float.toString`/`Double.toString` and escapes strings itself. A
faithful port has to do the same, otherwise a float32 would be written with the
precision of a double and the files would differ.

Two entry points:
* `record_text(...)` - the JSON text of one record,
* `properties_data(...)` - the same tree as Python data, for comparisons.
"""
from __future__ import annotations

import math
import re
import struct

from .javafmt import java_float32, java_float64
from .properties import (ArrayPropertyValue, PropertiesSet, PropertyValue,
                         StringInfo, Position, BitField, Vector, Double)


_ESCAPE = re.compile(r'["\\\x00-\x1f]')


def json_string(text: str) -> str:
    if not _ESCAPE.search(text):
        return '"' + text + '"'
    out = ['"']
    for char in text:
        if char in '"\\':
            out.append('\\' + char)
        elif ord(char) < 32:
            out.append('\\u%04x' % ord(char))
        else:
            out.append(char)
    out.append('"')
    return ''.join(out)


def number_text(value) -> str:
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return 'null'
        if isinstance(value, Double):
            return java_float64(value)
        # A float that came from a 32-bit field must be printed as one.
        return java_float32(_narrow(value))
    return str(value)


def _narrow(value: float) -> float:
    return struct.unpack('<f', struct.pack('<f', value))[0]


def value_text(value, context=None) -> str:
    if value is None:
        return 'null'
    if isinstance(value, PropertiesSet):
        return properties_text(value, context)
    if isinstance(value, (list, tuple)):
        return '[' + ','.join(value_text(item, context) for item in value) + ']'
    if isinstance(value, (int, float, bool)):
        return number_text(value)
    if isinstance(value, str):
        return json_string(value)
    if isinstance(value, Position):
        return ('{"opaque_type":%s,"display":%s}'
                % (json_string('delta.games.lotro.dat.data.DatPosition'),
                   json_string(position_text(value))))
    if isinstance(value, BitField):
        return ('{"opaque_type":%s,"display":%s}'
                % (json_string('java.util.BitSet'), json_string(bit_set_text(value))))
    if isinstance(value, Vector):
        return ('{"opaque_type":%s,"display":%s}'
                % (json_string('delta.common.utils.math.geometry.Vector3D'),
                   json_string('x=%s,y=%s,z=%s' % (java_float32(value.x),
                                                   java_float32(value.y),
                                                   java_float32(value.z)))))
    return ('{"opaque_type":%s,"display":%s}'
            % (json_string(type(value).__name__), json_string(str(value))))


def property_text(item: PropertyValue, context=None) -> str:
    if isinstance(item, ArrayPropertyValue):
        return '[' + ','.join(property_text(child, context) for child in item.items) + ']'
    if isinstance(item.complement, StringInfo):
        if context is None:
            # Without the string layer the structure is kept and the texts stay empty.
            return '{"value":null,"texts":{}}'
        info = item.complement
        value, texts = context.value_and_texts(info)
        fields = ','.join(json_string(locale) + ':' +
                          ('null' if text is None else json_string(text))
                          for locale, text in texts.items())
        key = ''
        if info.literal is None:
            key = ',"key":' + json_string('key:%d:%d' % (info.data_id, info.token))
        return ('{"value":%s,"texts":{%s}%s}'
                % ('null' if value is None else json_string(value), fields, key))
    return value_text(item.value, context)


def properties_text(props: PropertiesSet, context=None) -> str:
    fields = [json_string(name) + ':' + property_text(item, context)
              for name, item in sorted(props.values.items())]
    return '{' + ','.join(fields) + '}'


def record_text(record_id: int, class_index: int | None, props: PropertiesSet,
                context=None) -> str:
    head = '"id":%s' % json_string('%08X' % record_id)
    if class_index is not None:
        head += ',"class_index":%d' % class_index
    return '{%s,"properties":%s}' % (head, properties_text(props, context))


def position_text(position: Position) -> str:
    longitude, latitude = _lon_lat(position)
    return ('R=%d,I=%d,C=%d,bx=%d,by=%d,x=%s,y=%s,z=%s => Lon=%s/lat=%s'
            % (position.region, position.instance, position.cell,
               position.block_x, position.block_y,
               java_float32(position.x), java_float32(position.y),
               java_float32(position.z), java_float32(longitude),
               java_float32(latitude)))


def _lon_lat(position: Position):
    origin_x, origin_y, scale, step = _narrow(29360.0), _narrow(24880.0), _narrow(0.005), _narrow(160.0)
    x = _narrow(_narrow(position.block_x * step) + position.x)
    y = _narrow(_narrow(position.block_y * step) + position.y)
    return _narrow(_narrow(x - origin_x) * scale), _narrow(_narrow(y - origin_y) * scale)


def lon_lat(position: Position):
    """The client's map coordinates for a position, in float32 arithmetic."""
    return _lon_lat(position)


def bit_set_text(field: BitField) -> str:
    return '{' + ', '.join(str(bit) for bit in field.bits) + '}'


# -- structured view, for tests -------------------------------------------

def value_data(value):
    if value is None:
        return None
    if isinstance(value, PropertiesSet):
        return {name: property_data(item) for name, item in sorted(value.values.items())}
    if isinstance(value, (list, tuple)):
        return [value_data(item) for item in value]
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return float(value) if isinstance(value, Double) else _narrow(value)
    if isinstance(value, (int, bool, str)):
        return value
    return value_text(value)


def property_data(item: PropertyValue):
    if isinstance(item, ArrayPropertyValue):
        return [property_data(child) for child in item.items]
    if isinstance(item.complement, StringInfo):
        return {'value': None, 'texts': {}}
    return value_data(item.value)


def properties_data(props: PropertiesSet):
    return {name: property_data(item) for name, item in sorted(props.values.items())}
