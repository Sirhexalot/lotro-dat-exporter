"""Only the documented Java front-ends may compile anything.

The record readers run in Python; a script that calls `javac` again would mean a
regression, or a new front-end that has to be listed here on purpose.
"""
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]

# No exporter compiles Java any more. Only DatSourceReader (as the reference for
# the parity test) and DidGeoExport (the NPC position dump) are still Java.
JAVA_USERS = set()


class NoJavaTest(unittest.TestCase):
    def test_only_documented_scripts_compile_java(self):
        users = {path.name for path in (HERE / 'exporters').glob('export_*.py')
                 if 'javac' in path.read_text(encoding='utf-8')}
        self.assertEqual(users, JAVA_USERS)

    def test_the_converted_scripts_read_in_python(self):
        converted = ['export_classes.py', 'export_effects.py', 'export_item_meta.py',
                     'export_item_sets.py', 'export_items.py', 'export_progressions.py',
                     'export_recipe_sources.py', 'export_rewards.py',
                     'export_travels.py', 'export_vendor_items.py']
        for name in converted:
            text = (HERE / 'exporters' / name).read_text(encoding='utf-8')
            self.assertIn('lotro_dat_exporter.dat.backend', text, name)
            self.assertNotIn('javac', text, name)


if __name__ == '__main__':
    unittest.main()
