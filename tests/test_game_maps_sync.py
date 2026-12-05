"""Guard the temporary game_maps duplicate.

The map reader is part of the catalogue builder now, but the website still
imports the plugin's copy for its map tree until the class/area/region stage.
Until then both files must stay identical, otherwise the builder and the site
could attribute the same position to different maps.
"""
import hashlib
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
PACKAGE = HERE / 'lotro_dat_exporter/catalogue/game_maps.py'
PLUGIN = HERE.parent / 'MagicQuestLog/tools/game_maps.py'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class GameMapsSyncTest(unittest.TestCase):
    def test_the_duplicate_is_identical(self):
        if not PLUGIN.is_file():
            self.skipTest('plugin checkout not present')
        self.assertEqual(digest(PACKAGE), digest(PLUGIN),
                         'game_maps.py differs between exporter and plugin; '
                         'update both until the map stage moves the web reader')


if __name__ == '__main__':
    unittest.main()
