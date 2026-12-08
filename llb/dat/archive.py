"""Read Turbine/LOTRO `.dat` archives.

The container format is not guessed: it was recovered from the decompiled
`delta-lotro-dat-utils` archive classes (Apache 2.0, Damien Morcellet) and is
reimplemented here. See `NOTICE` for the attribution.

Layout, as the client writes it:

* the super block sits at offset 320 and is 104 bytes long,
* a directory is a 2452-byte record: a file count at 496, up to 62
  (block size, offset) pointers, then 32-byte file entries from 500 on,
* an entry is stored as a block chain: an 8-byte header, the first chunk, and
  one (size, offset) pointer per extra chunk,
* a compressed entry carries four bytes of header in front of a zlib stream.

Nothing here writes to the archive; every method only reads.
"""
from __future__ import annotations

import os
import struct
import threading
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

MAGIC = 21570
SUPERBLOCK_OFFSET = 320
SUPERBLOCK_SIZE = 104
DIRECTORY_SIZE = 2452
ROOT_BLOCK_SIZE = 2460
MAX_DIRECTORY_ENTRIES = 61
MAX_CHAIN_STEPS = 1000

# The modern block header: how many extra chunks follow, and a legacy marker.
BLOCK_HEADER_SIZE = 8
BLOCK_POINTER_SIZE = 8


def _u16(buffer, offset):
    return struct.unpack_from('<H', buffer, offset)[0]


def _u32(buffer, offset):
    return struct.unpack_from('<I', buffer, offset)[0]


@dataclass(frozen=True)
class FileEntry:
    """One file inside an archive, as the directory records it."""

    index: int
    file_id: int
    file_offset: int
    version: int
    timestamp: int
    size: int
    block_size: int
    flags: int
    policy: int

    @property
    def is_compressed(self) -> bool:
        return bool(self.flags & 1)


@dataclass
class Directory:
    """One node of the archive's directory tree."""

    offset: int
    block_size: int
    files: list[FileEntry] = field(default_factory=list)
    directories: list['Directory'] = field(default_factory=list)
    loaded: bool = False


class DatArchive:
    """A read-only handle on one `.dat` file."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._fd: int | None = None
        self.block_size = 0
        self.total_size = 0
        self.dat_pack_version = 0
        self.engine_version = 0
        self.root: Directory | None = None
        self._entries: dict[int, FileEntry] | None = None
        # Windows has no os.pread, so the fallback seeks and reads; one lock
        # keeps concurrent readers from moving the file pointer underneath
        # each other.
        self._lesesperre = threading.Lock()

    # -- lifecycle ---------------------------------------------------------

    def open(self) -> 'DatArchive':
        # O_BINARY matters on Windows: without it the handle is in text mode,
        # where 0x1A counts as end of file and CR LF pairs get translated — a
        # read then stops after a few hundred bytes of binary data.
        self._fd = os.open(self.path, os.O_RDONLY | getattr(os, 'O_BINARY', 0))
        header = self._read_at(SUPERBLOCK_OFFSET, SUPERBLOCK_SIZE)
        magic = _u32(header, 0)
        if magic != MAGIC:
            raise ValueError(
                'Not a LOTRO DAT archive: magic %d, expected %d' % (magic, MAGIC))
        self.block_size = _u32(header, 4)
        self.total_size = _u32(header, 8)
        self.dat_pack_version = _u32(header, 52)
        self.engine_version = _u32(header, 56)
        root_offset = _u32(header, 32)
        if root_offset < 0 or root_offset >= self.path.stat().st_size:
            raise ValueError('Root directory offset %d is outside the file' % root_offset)
        self.root = Directory(root_offset, ROOT_BLOCK_SIZE)
        return self

    def close(self):
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None

    def __enter__(self):
        return self.open()

    def __exit__(self, *exc_info):
        self.close()

    # -- raw reads ---------------------------------------------------------

    def _read_at(self, offset: int, length: int) -> bytes:
        if self._fd is None:
            raise RuntimeError('Archive is not open')
        if length <= 0:
            return b''
        if hasattr(os, 'pread'):
            data = os.pread(self._fd, length, offset)
        else:
            with self._lesesperre:
                os.lseek(self._fd, offset, os.SEEK_SET)
                data = os.read(self._fd, length)
        if len(data) != length:
            raise ValueError(
                'Short read at %d: %d of %d bytes' % (offset, len(data), length))
        return data

    # -- blocks ------------------------------------------------------------

    def read_block_at(self, offset: int, block_size: int, size: int) -> bytes:
        """Reassemble one stored entry of `size` bytes from its block chain."""
        if size == 0:
            return b''
        header = self._read_at(offset, BLOCK_HEADER_SIZE)
        extra_blocks = _u32(header, 0)
        legacy = _u32(header, 4)
        if legacy != 0:
            return self._read_legacy_block_at(offset, block_size, size)

        first_size = block_size - BLOCK_HEADER_SIZE - extra_blocks * BLOCK_POINTER_SIZE
        if first_size > size:
            first_size = size
        if first_size < 0:
            first_size = 0
        position = offset + BLOCK_HEADER_SIZE
        first_chunk = self._read_at(position, first_size)
        position += first_size

        pointers = self._read_at(position, extra_blocks * BLOCK_POINTER_SIZE) if extra_blocks else b''
        result = bytearray(size)
        result[:len(first_chunk)] = first_chunk
        index = len(first_chunk)
        for i in range(extra_blocks):
            chunk_size = _u32(pointers, i * BLOCK_POINTER_SIZE)
            chunk_offset = _u32(pointers, i * BLOCK_POINTER_SIZE + 4)
            take = min(chunk_size, size - index)
            if take <= 0:
                break
            result[index:index + take] = self._read_at(chunk_offset, take)
            index += take
        return bytes(result)

    def _read_legacy_block_at(self, offset: int, block_size: int, size: int) -> bytes:
        """The pre-111 chain: chunks are written from the end backwards."""
        result = bytearray(size)
        position = size
        read = 0
        current_size = block_size
        at = offset
        for _ in range(MAX_CHAIN_STEPS):
            next_size, next_offset = struct.unpack('<II', self._read_at(at, BLOCK_HEADER_SIZE))
            if next_size == 0:
                remaining = size - read
                if remaining > 0:
                    result[0:remaining] = self._read_at(at + BLOCK_HEADER_SIZE, remaining)
                return bytes(result)
            take = current_size - BLOCK_HEADER_SIZE
            position -= take
            if position < 0:
                raise ValueError('Legacy block chain overruns its entry')
            result[position:position + take] = self._read_at(at + BLOCK_HEADER_SIZE, take)
            read += take
            at = next_offset
            current_size = next_size
        raise ValueError('Legacy block chain did not terminate after %d steps' % MAX_CHAIN_STEPS)

    # -- directories -------------------------------------------------------

    def load_directory(self, directory: Directory) -> Directory:
        if directory.loaded:
            return directory
        data = self.read_block_at(directory.offset, directory.block_size, DIRECTORY_SIZE)
        count = _u32(data, 496)
        if count > MAX_DIRECTORY_ENTRIES:
            raise ValueError('Directory at %d claims %d entries' % (directory.offset, count))

        for i in range(count + 1):
            block_size = _u32(data, i * 8)
            if block_size == 0:
                continue
            directory.directories.append(Directory(_u32(data, 4 + i * 8), block_size))

        for i in range(count):
            base = 500 + i * 32
            directory.files.append(FileEntry(
                index=i,
                flags=_u16(data, base),
                policy=_u16(data, base + 2),
                file_id=_u32(data, base + 4),
                file_offset=_u32(data, base + 8),
                size=_u32(data, base + 12),
                timestamp=_u32(data, base + 16),
                version=_u32(data, base + 20),
                block_size=_u32(data, base + 24),
            ))
        directory.loaded = True
        return directory

    def iter_entries(self) -> Iterator[FileEntry]:
        """Every file entry of the archive, depth first."""
        stack = [self.root]
        while stack:
            directory = self.load_directory(stack.pop())
            yield from directory.files
            stack.extend(reversed(directory.directories))

    # -- entries -----------------------------------------------------------

    def index(self) -> dict[int, FileEntry]:
        if self._entries is None:
            self._entries = {entry.file_id: entry for entry in self.iter_entries()}
        return self._entries

    def entry(self, file_id: int) -> FileEntry | None:
        return self.index().get(file_id)

    def load_entry(self, entry: FileEntry) -> bytes:
        data = self.read_block_at(entry.file_offset, entry.block_size, entry.size)
        if entry.is_compressed:
            data = _inflate(data)
        return data

    def read(self, file_id: int) -> bytes | None:
        entry = self.entry(file_id)
        return None if entry is None else self.load_entry(entry)

    def read_prefix(self, entry: FileEntry, length: int) -> bytes:
        """The first `length` bytes of an entry, inflating only that much."""
        data = self.read_block_at(entry.file_offset, entry.block_size, entry.size)
        if not entry.is_compressed:
            return data[:length]
        if len(data) <= 4:
            return b''
        return zlib.decompressobj().decompress(data[4:], length)


def _inflate(data: bytes) -> bytes:
    """A compressed entry: four bytes of header, then a zlib stream."""
    if len(data) <= 4:
        return b''
    try:
        return zlib.decompress(data[4:])
    except zlib.error:
        # Some entries are stored with the zlib header first; keep them usable.
        return zlib.decompress(data)
