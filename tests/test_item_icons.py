"""Check client surface icon decoding against Companion's reference ZIP."""
import io
import sys
import unittest
import zipfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / 'exporters'))

from export_item_icons import DEFAULT_CLIENT, decode_surface, icon_archives, load_icon_ids
from llb.dat.archive import DatArchive

ICON_ID = 1090519170
AUX_ICON_ID = 0x410E504F
COMPANION_ZIP = Path(
    '/Users/adrian/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib/itemIcons.zip')


class ItemIconTest(unittest.TestCase):
    def test_mount_catalogue_contributes_its_skill_icons(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'mounts.json'
            path.write_text(json.dumps({'mounts': [
                {'id': 1, 'icon': 1091564742,
                 'variants': [{'id': 1, 'icon': 1091564742},
                              {'id': 2, 'icon': 1091564743}]},
                {'id': 3, 'icon': None, 'variants': []},
            ]}), encoding='utf-8')
            self.assertEqual(load_icon_ids(path, 'mounts'), [1091564742, 1091564743])

    def test_decoded_pixels_match_companion_reference(self):
        self.assert_icon_matches_companion(ICON_ID)

    def test_aux_surface_pixels_match_companion_reference(self):
        self.assert_icon_matches_companion(AUX_ICON_ID)

    def assert_icon_matches_companion(self, icon_id):
        paths = icon_archives(DEFAULT_CLIENT)
        if not paths or not COMPANION_ZIP.is_file():
            self.skipTest('client DAT archives or Companion reference ZIP are not available')
        data = None
        for archive_path in paths:
            with DatArchive(archive_path).open() as archive:
                data = archive.read(icon_id)
            if data is not None:
                break
        if data is None:
            self.skipTest('reference icon is not in the available client DAT archives')
        with zipfile.ZipFile(COMPANION_ZIP) as reference_zip:
            reference = Image.open(io.BytesIO(
                reference_zip.read('items/%d.png' % icon_id))).convert('RGBA')
        actual = decode_surface(data).convert('RGBA')
        self.assertEqual(actual.size, (32, 32))
        self.assertEqual(actual.size, reference.size)
        self.assertEqual(actual.tobytes(), reference.tobytes())


if __name__ == '__main__':
    unittest.main()
