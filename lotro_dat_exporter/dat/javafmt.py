"""Format numbers the way Java's `Float.toString`/`Double.toString` do.

The export writes opaque library objects as their `toString()` text, and those
strings carry floats. Matching them byte for byte needs Java's rules: the
shortest decimal that round-trips, plain notation from 1e-3 up to 1e7, scientific
outside, and always at least one digit after the point.
"""
from __future__ import annotations

import math
import struct
from decimal import Decimal


def _shortest(value: float, pack, digits: int) -> str:
    for precision in range(1, digits + 1):
        text = '%.*g' % (precision, value)
        if pack(float(text)) == value:
            return text
    return repr(value)


def _pack32(value: float) -> float:
    return struct.unpack('<f', struct.pack('<f', value))[0]


def _pack64(value: float) -> float:
    return value


def _java_notation(text: str) -> str:
    decimal = Decimal(text)
    sign, digits, exponent = decimal.as_tuple()
    if not isinstance(exponent, int):
        return text
    leading = exponent + len(digits) - 1
    body = ''.join(str(d) for d in digits)
    negative = '-' if sign else ''
    if -3 <= leading < 7:
        if leading >= 0:
            whole = body[:leading + 1].ljust(leading + 1, '0')
            fraction = body[leading + 1:] or '0'
        else:
            whole = '0'
            fraction = '0' * (-leading - 1) + body
        return '%s%s.%s' % (negative, whole, fraction)
    mantissa = body[0] + '.' + (body[1:] or '0')
    return '%s%sE%d' % (negative, mantissa, leading)


def java_float32(value: float) -> str:
    if math.isnan(value):
        return 'NaN'
    if math.isinf(value):
        return 'Infinity' if value > 0 else '-Infinity'
    if value == 0.0:
        return '-0.0' if math.copysign(1.0, value) < 0 else '0.0'
    return _java_notation(_shortest(value, _pack32, 9))


def java_float64(value: float) -> str:
    if math.isnan(value):
        return 'NaN'
    if math.isinf(value):
        return 'Infinity' if value > 0 else '-Infinity'
    if value == 0.0:
        return '-0.0' if math.copysign(1.0, value) < 0 else '0.0'
    return _java_notation(_shortest(value, _pack64, 17))
