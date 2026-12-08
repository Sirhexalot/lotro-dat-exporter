"""The DAT container reader must decode a hand-built archive exactly.

The fixture is written byte by byte in the format the client uses, so these
tests need no game installation: they prove the header, the directory, the block
chain and the decompression on their own.
"""
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from llb.dat import DatArchive

MAGIC = 21570
SUPERBLOCK_OFFSET = 320
ROOT_DIRECTORY_OFFSET = 0x1000
DIRECTORY_SIZE = 2452
ROOT_BLOCK_SIZE = 2460
FIRST_ENTRY_OFFSET = 0x2000


def build_archive(path, entries):
    """Write a minimal archive.

    `entries` is a list of (file_id, payload, compressed, first_chunk_size).
    `first_chunk_size` splits the payload over a second block, which exercises
    the extra-block pointer table.
    """
    data = bytearray(0x10000)
    blocks = []

    position = FIRST_ENTRY_OFFSET
    directory_entries = []
    for index, (file_id, payload, compressed, first_size) in enumerate(entries):
        stored = b'\x00\x00\x00\x00' + zlib.compress(payload) if compressed else payload
        first_size = min(first_size, len(stored)) if first_size else len(stored)
        rest = stored[first_size:]
        extra = 1 if rest else 0
        block_size = 8 + first_size + 8 * extra

        header = struct.pack('<II', extra, 0)
        block = bytearray(header + stored[:first_size])
        if rest:
            extra_offset = position + len(block) + 8
            block += struct.pack('<II', len(rest), extra_offset)
            blocks.append((extra_offset, rest))
        blocks.append((position, bytes(block)))
        directory_entries.append((index, file_id, position, len(stored), block_size, compressed))
        position += len(block) + 0x100

    directory = bytearray(DIRECTORY_SIZE)
    struct.pack_into('<I', directory, 496, len(directory_entries))
    for index, file_id, offset, size, block_size, compressed in directory_entries:
        base = 500 + index * 32
        struct.pack_into('<H', directory, base, 1 if compressed else 0)
        struct.pack_into('<I', directory, base + 4, file_id)
        struct.pack_into('<I', directory, base + 8, offset)
        struct.pack_into('<I', directory, base + 12, size)
        struct.pack_into('<I', directory, base + 24, block_size)

    directory_block = struct.pack('<II', 0, 0) + bytes(directory)
    assert len(directory_block) == ROOT_BLOCK_SIZE

    struct.pack_into('<I', data, SUPERBLOCK_OFFSET, MAGIC)
    struct.pack_into('<I', data, SUPERBLOCK_OFFSET + 4, 256)
    struct.pack_into('<I', data, SUPERBLOCK_OFFSET + 32, ROOT_DIRECTORY_OFFSET)
    struct.pack_into('<I', data, SUPERBLOCK_OFFSET + 52, 112)
    struct.pack_into('<I', data, SUPERBLOCK_OFFSET + 56, 3)
    data[ROOT_DIRECTORY_OFFSET:ROOT_DIRECTORY_OFFSET + ROOT_BLOCK_SIZE] = directory_block
    for offset, block in blocks:
        data[offset:offset + len(block)] = block
    struct.pack_into('<I', data, SUPERBLOCK_OFFSET + 8, len(data))
    Path(path).write_bytes(bytes(data))
    return position


class DatArchiveTest(unittest.TestCase):
    def test_reads_a_plain_entry(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'client_gamelogic.dat'
            build_archive(path, [(0x70000001, b'\x01\x02\x03\x04' + struct.pack('<I', 1398), False, 0)])
            with DatArchive(path) as archive:
                entry = archive.entry(0x70000001)
                self.assertIsNotNone(entry)
                self.assertFalse(entry.is_compressed)
                data = archive.load_entry(entry)
        self.assertEqual(data, b'\x01\x02\x03\x04' + struct.pack('<I', 1398))

    def test_reads_a_compressed_entry(self):
        payload = bytes(range(256)) * 4
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'client_gamelogic.dat'
            build_archive(path, [(0x70000002, payload, True, 0)])
            with DatArchive(path) as archive:
                entry = archive.entry(0x70000002)
                self.assertTrue(entry.is_compressed)
                self.assertEqual(archive.load_entry(entry), payload)

    def test_reassembles_a_split_entry(self):
        payload = b'first-part|' + bytes(range(200))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'client_gamelogic.dat'
            build_archive(path, [(0x70000003, payload, False, 10)])
            with DatArchive(path) as archive:
                self.assertEqual(archive.load_entry(archive.entry(0x70000003)), payload)

    def test_reads_only_the_prefix(self):
        payload = struct.pack('<I', 0xDEADBEEF) + b'x' * 5000
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'client_gamelogic.dat'
            build_archive(path, [(0x70000004, payload, True, 0)])
            with DatArchive(path) as archive:
                entry = archive.entry(0x70000004)
                self.assertEqual(archive.read_prefix(entry, 8), payload[:8])

    def test_reads_without_pread(self):
        """Windows has no os.pread; the seek fallback must decode the same bytes."""
        import os
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'client_gamelogic.dat'
            build_archive(path, [(0x70000001, b'ohne pread', False, 0)])
            hatte = hasattr(os, 'pread')
            vorher = getattr(os, 'pread', None)
            if hatte:
                del os.pread
            try:
                with DatArchive(path) as archive:
                    self.assertEqual(archive.read(0x70000001), b'ohne pread')
            finally:
                if hatte:
                    os.pread = vorher

    def test_lists_every_entry(self):
        entries = [(0x70000010 + i, b'x' * (i + 1), False, 0) for i in range(3)]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'client_gamelogic.dat'
            build_archive(path, entries)
            with DatArchive(path) as archive:
                self.assertEqual(sorted(archive.index()),
                                 [0x70000010, 0x70000011, 0x70000012])
                self.assertIsNone(archive.read(0x70000099))

    def test_rejects_a_foreign_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'client_gamelogic.dat'
            path.write_bytes(b'\x00' * 0x1000)
            with self.assertRaises(ValueError):
                DatArchive(path).open()


if __name__ == '__main__':
    unittest.main()
