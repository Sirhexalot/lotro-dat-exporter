"""Read the client's enum tables.

An enum table is a record with two groups: plain key/text pairs and key/string
info pairs, where the text comes from a per-locale string table. A table can name
a base table whose entries are merged in afterwards.

Ported from the decompiled `EnumMapperLoader` of `delta-lotro-dat-utils`
(Apache 2.0, Damien Morcellet); see `NOTICE`.
"""
from __future__ import annotations

from dataclasses import dataclass

from .properties import Reader, StringInfo, read_string_info


@dataclass
class EnumEntry:
    text: str | None
    info: StringInfo | None


def load_enum_entries(archive, data_id: int, context) -> dict[int, EnumEntry]:
    """key -> entry, base table merged in last, as the client's manager does."""
    data = archive.read(data_id)
    if data is None:
        raise ValueError('Enum table not found: 0x%08X' % data_id)
    reader = Reader(data)
    reader.u32()                      # table id
    base_id = reader.u32()
    entries: dict[int, EnumEntry] = {}
    for _ in range(reader.tsize()):
        key = reader.u32()
        entries[key] = EnumEntry(reader.pascal(), None)
    for _ in range(reader.tsize()):
        key = reader.u32()
        info = read_string_info(reader)
        # A string info that does not resolve to a format is dropped.
        if context.format_for(info) is not None:
            entries[key] = EnumEntry(None, info)
    if base_id:
        for key, entry in load_enum_entries(archive, base_id, context).items():
            entries[key] = entry
    return entries
