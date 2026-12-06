"""Read source records from the client in Python.

This is the job `DatSourceReader.java` did: for a record id, report the class the
client stored and the record's properties as one JSON line. The class-2461 geo
record is a WState object graph, which is not ported yet; it is reported as
`needs-wstate` so the caller can decide what to do.
"""
from __future__ import annotations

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

    def _archive_for(self, data_id: int) -> DatArchive:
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
            return None, NEEDS_WSTATE
        data = self.archive.read(record_id + DBPROPERTIES_OFFSET)
        if data is None:
            return None, 'properties missing'
        properties = self.decoder.decode(data)
        return record_text(record_id, class_index, properties, self.context), None

    def records(self, ids) -> Iterator[tuple[int, str | None, str | None]]:
        for record_id in ids:
            text, reason = self.record(record_id)
            yield record_id, text, reason

    def places(self, record_id: int) -> str:
        """The client's named places table, as the backend writes it."""
        archive = self._archive_for(record_id)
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
