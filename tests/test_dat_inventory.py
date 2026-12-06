"""The Python inventory must agree with the recorded Java inventory.

The recorded file was written by `DatInventory.java` on 03.11.2026. A game patch
may add or remove entries since, so the test compares the classes of every id
that still exists: a wrong block, directory or decompression step would change
those numbers.
"""
import importlib.util
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
GOLDEN = (Path.home() / 'Developer/Lotro/lotro-data'
          / 'full-dat-en-de-fr-2026-11-03/inventory.tsv')


def load_tool():
    spec = importlib.util.spec_from_file_location(
        'dat_inventory', HERE / 'tools/dat_inventory.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DatInventoryTest(unittest.TestCase):
    def test_classes_match_the_java_inventory(self):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            self.skipTest('LOTRO client not installed')
        if not GOLDEN.is_file():
            self.skipTest('recorded inventory not present')

        sys.path.insert(0, str(HERE))
        tool = load_tool()
        with tool.DatArchive(CLIENT / 'client_gamelogic.dat') as archive:
            rows, prefixes = tool.inventory(archive)

        current = {'%08X' % file_id: cls for file_id, cls in rows}
        golden = {}
        for line in GOLDEN.read_text(encoding='utf-8').splitlines():
            if line.strip():
                ident, cls = line.split('\t')
                golden[ident] = int(cls)

        self.assertGreater(len(current), 0)
        self.assertGreater(len(prefixes), 0)

        shared = set(current) & set(golden)
        self.assertGreater(len(shared), len(golden) * 0.9,
                           'more than a tenth of the recorded ids vanished')
        mismatches = [(ident, golden[ident], current[ident])
                      for ident in shared if golden[ident] != current[ident]]
        self.assertEqual(mismatches[:5], [],
                         '%d ids changed class' % len(mismatches))


if __name__ == '__main__':
    unittest.main()
