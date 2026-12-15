"""Read source records from the client in Python.

This is the job `DatSourceReader.java` did: for a record id, report the class the
client stored and the record's properties as one JSON line. The class-2461 geo
record is a WState object graph, which is not ported yet; it is reported as
`needs-wstate` so the caller can decide what to do.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Iterator

from . import DatArchive
from .jsonout import json_string, lon_lat, record_text
from .javafmt import java_float32
from .properties import (DBPROPERTIES_OFFSET, PROPERTY_REGISTRY_ID, Reader,
                         PropertyDecoder, load_registry, read_position)
from .strings import (KnownVariables, StringsManager, TextContext, LOCALE_FILES)

PLACES_ID = 0x0E000004
WSTATE_CLASSES = {2461}

NEEDS_WSTATE = 'needs-wstate'


class DatSource:
    """The client's records, decoded in Python."""

    def __init__(self, client: Path, languages=('en', 'de', 'fr'), default: str | None = None):
        self.client = Path(client)
        self.languages = list(languages)
        self.default = default or self.languages[0]
        self.archive: DatArchive | None = None
        self.general: DatArchive | None = None
        self.classes = None
        self.decoder: PropertyDecoder | None = None
        self.context: TextContext | None = None
        self.managers: dict[str, StringsManager] = {}

    def open(self) -> 'DatSource':
        path = self.client / 'client_gamelogic.dat'
        if not path.is_file():
            raise FileNotFoundError('Client archive not found: %s' % path)
        self.archive = DatArchive(path).open()
        registry = load_registry(self.archive.read(PROPERTY_REGISTRY_ID))
        self.decoder = PropertyDecoder(registry)

        known = KnownVariables.load()
        for locale in self.languages:
            for name in LOCALE_FILES.get(locale, ()):
                candidate = self.client / name
                if candidate.is_file():
                    self.managers[locale] = StringsManager(DatArchive(candidate).open(), known)
                    break
            else:
                raise FileNotFoundError(
                    'Locale archive for "%s" not found in %s' % (locale, self.client))
        self.context = TextContext(self.managers, known, self.default)
        return self

    def archive_for(self, data_id: int) -> DatArchive:
        """Gamelogic holds 0x7…, the general archive holds the places table."""
        if 0x07000000 <= data_id <= 0x07FFFFFF:
            return self.archive
        if self.general is None:
            path = self.client / 'client_general.dat'
            if not path.is_file():
                raise FileNotFoundError('General archive not found: %s' % path)
            self.general = DatArchive(path).open()
        return self.general

    def close(self):
        for manager in self.managers.values():
            manager.archive.close()
        self.managers.clear()
        if self.general is not None:
            self.general.close()
            self.general = None
        if self.archive is not None:
            self.archive.close()
            self.archive = None

    def __enter__(self):
        return self.open()

    def __exit__(self, *exc_info):
        self.close()

    # -- records -----------------------------------------------------------

    def record(self, record_id: int) -> tuple[str | None, str | None]:
        """-> (JSON line, reason). Exactly one of them is set."""
        if self.archive is None:
            raise RuntimeError('DatSource is not open')
        if record_id == PLACES_ID:
            return self.places(record_id), None
        entry = self.archive.entry(record_id)
        if entry is None:
            return None, 'record missing'
        head = self.archive.read_prefix(entry, 8)
        if len(head) < 8:
            return None, 'record shorter than 8 bytes'
        class_index = struct.unpack_from('<I', head, 4)[0]
        if class_index in WSTATE_CLASSES:
            return self.geo_record(record_id), None
        data = self.archive.read(record_id + DBPROPERTIES_OFFSET)
        if data is None:
            return None, 'properties missing'
        properties = self.decoder.decode(data)
        return record_text(record_id, class_index, properties, self.context), None

    def records(self, ids) -> Iterator[tuple[int, str | None, str | None]]:
        for record_id in ids:
            text, reason = self.record(record_id)
            yield record_id, text, reason

    def geo_record(self, record_id: int) -> str:
        """The class-2461 record: a WState graph whose instance holds the geo data."""
        from .geo import GEO_ATTRIBUTE, locations_json
        from .wstate import CLASS_LIBRARY_ID, decode_wstate, load_classes_registry
        if self.classes is None:
            self.classes = load_classes_registry(self.archive.read(CLASS_LIBRARY_ID))
        data_set = decode_wstate(self.archive.read(record_id), self.classes)
        instance = data_set.value_for_orphan()
        geo = instance.get(GEO_ATTRIBUTE) if instance is not None else None
        if geo is None:
            raise ValueError('No geo data in record %08X' % record_id)
        return '{"id":%s,"class_index":2461,"properties":%s}' % (
            json_string('%08X' % record_id), locations_json(geo.achievements))

    def places(self, record_id: int) -> str:
        """The client's named places table, as the backend writes it."""
        archive = self.archive_for(record_id)
        data = archive.read(record_id)
        if data is None:
            raise ValueError('Places table missing: %08X' % record_id)
        reader = Reader(data)
        stored = reader.u32()
        if stored != record_id:
            raise ValueError('Places table id mismatch: 0x%08X != 0x%08X' % (stored, record_id))
        rows = []
        for _ in range(reader.tsize()):
            name = reader.utf16()
            position = read_position(reader)
            area = reader.u32()
            echo = reader.u32()
            if echo != area:
                raise ValueError('Places area mismatch: %d != %d' % (echo, area))
            longitude, latitude = lon_lat(position)
            rows.append('{"name":%s,"region":%d,"longitude":%s,"latitude":%s,'
                        '"area":%d,"block_x":%d,"block_y":%d}'
                        % (json_string(name), position.region,
                           java_float32(longitude), java_float32(latitude),
                           area, position.block_x, position.block_y))
        return '{"id":%s,"places":[%s]}' % (json_string('%08X' % record_id), ','.join(rows))


# -- convenience for the export scripts ------------------------------------

_SOURCES: dict[tuple, DatSource] = {}


def as_id(value) -> int:
    """An id given as int or as an 8-digit hex string."""
    return value if isinstance(value, int) else int(str(value).strip(), 16)


def source_for(client, languages=('en', 'de', 'fr'), default=None) -> DatSource:
    """One open reader per client and language set, reused across calls."""
    key = (str(Path(client).resolve()), tuple(languages))
    if key not in _SOURCES:
        _SOURCES[key] = DatSource(client, languages, default).open()
    return _SOURCES[key]


def close_sources():
    for source in _SOURCES.values():
        source.close()
    _SOURCES.clear()


def read_records(client, languages, ids, default=None):
    """Decode ids into ({id: record}, [{'id', 'error'}])."""
    source = source_for(client, languages, default)
    records, errors = {}, []
    for value in sorted(set(ids), key=as_id):
        record_id = as_id(value)
        text, reason = source.record(record_id)
        if text is None:
            errors.append({'id': '%08X' % record_id, 'error': reason})
            continue
        row = json.loads(text)
        if 'error' in row:
            errors.append(row)
            continue
        records[row['id']] = row
    return records, errors


DATA_ID_MAP_ID = 0x28000000


def decode_data_id_map(data: bytes) -> dict[str, int]:
    """A client DID map's label -> data id entries.

    The map is a sequence of blocks: pairs of key/data id, then the same number
    of key/ascii-label entries; labels use the client's VLE-prefixed ASCII form.
    """
    reader = Reader(data)
    reader.u32()  # map id
    result: dict[str, int] = {}
    while reader.remaining:
        count = reader.tsize()
        pairs = {}
        for _ in range(count):
            key = reader.u32()
            pairs[key] = reader.u32()
        second = reader.tsize()
        if second != count:
            raise ValueError('DID map block counts differ: %d != %d' % (count, second))
        labels = {}
        for _ in range(count):
            key = reader.u32()
            labels[key] = reader.pascal()
        for key, value in pairs.items():
            label = labels.get(key)
            if label is not None:
                result[label] = value
    return result


def weenie_content_id(client, name: str) -> int:
    """Resolve a WeenieContent directory entry (e.g. CooldownControl)."""
    source = source_for(client, ('en',))
    data = source.archive_for(DATA_ID_MAP_ID).read(DATA_ID_MAP_ID)
    if data is None:
        raise ValueError('Missing DID map: %08X' % DATA_ID_MAP_ID)
    root = decode_data_id_map(data).get('WEENIECONTENT')
    if not root:
        raise ValueError('No WEENIECONTENT entry in DID map')
    data = source.archive_for(root).read(root)
    if data is None:
        raise ValueError('Missing WeenieContent map: %08X' % root)
    result = decode_data_id_map(data).get(name)
    if not result:
        raise ValueError('WeenieContent entry not found: %s' % name)
    return result


def virtue_map(client) -> dict[int, int]:
    """The trait control record's virtue map: property id -> trait id."""
    from .strings import hash_name
    from .wstate import CLASS_LIBRARY_ID, decode_wstate, load_classes_registry

    source = source_for(client, ['en'])
    registry = load_classes_registry(source.archive.read(CLASS_LIBRARY_ID))
    data_set = decode_wstate(source.archive.read(0x7000025B), registry)
    control = data_set.value_for_orphan()
    if control is None:
        raise ValueError('No trait control record decoded')
    properties = control.get(str(hash_name('m_aahVirtues'))) or control.get_index(0)
    if not isinstance(properties, dict):
        raise ValueError('No virtue map in the trait control record')
    return {int(value): int(key) for key, value in properties.items()}


def write_records(client, languages, ids, output):
    """Decode ids into `output` as JSONL; returns (count, errors)."""
    source = source_for(client, languages)
    count, errors = 0, []
    with Path(output).open('w', encoding='utf-8') as handle:
        for value in sorted(set(ids), key=as_id):
            record_id = as_id(value)
            text, reason = source.record(record_id)
            if text is None:
                errors.append({'id': '%08X' % record_id, 'error': reason})
                continue
            handle.write(text + '\n')
            count += 1
    return count, errors
