"""Read-only access to the LOTRO client's `.dat` archives."""

from .archive import DatArchive, Directory, FileEntry

__all__ = ['DatArchive', 'Directory', 'FileEntry']
