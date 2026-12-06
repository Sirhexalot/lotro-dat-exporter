"""The client's progressions must match the lore file field by field."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LIBRARIES = Path('/Users/adrian/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib')
DATA = Path.home() / 'Developer/Lotro/lotro-data'
INVENTORY = DATA / 'full-dat-en-de-fr-2026-11-03/inventory.tsv'
XML = (Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion'
       / 'app/data/lore/progressions.xml')


class ProgressionExportTest(unittest.TestCase):
    def test_matches_the_lore_file(self):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            self.skipTest('LOTRO client not installed')
        if not LIBRARIES.is_dir() or not INVENTORY.is_file() or not XML.is_file():
            self.skipTest('jars, inventory or reference not present')
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'progressions.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_progressions.py'),
                            '--client', str(CLIENT), '--libraries', str(LIBRARIES),
                            '--inventory', str(INVENTORY), '--output', str(target)],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            generated = json.loads(target.read_text(encoding='utf-8'))['progressions']
        text = XML.read_text(encoding='utf-8')
        reference = {}
        for match in re.finditer(r'<linearInterpolationProgression identifier="(\d+)"[^>]*>'
                                 r'(.*?)</linearInterpolationProgression>', text, re.S):
            points = [[int(x), float(y)] for x, y in
                      re.findall(r'<point x="(\d+)" y="(-?[\d.]+)"/>', match.group(2))]
            reference['%08X' % int(match.group(1))] = points
        self.assertGreaterEqual(len(generated), len(reference))
        differences = [ident for ident, points in reference.items()
                       if generated.get(ident) != points]
        self.assertEqual(differences, [], 'progressions differ: %s' % differences[:3])

    def test_every_progression_names_its_kind(self):
        """The item search needs the array progressions only.

        An array progression has one value per level (the item level curve); a
        linear one interpolates between breakpoints and is no such curve.
        """
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            self.skipTest('LOTRO client not installed')
        if not INVENTORY.is_file():
            self.skipTest('inventory not present')
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'progressions.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_progressions.py'),
                            '--client', str(CLIENT), '--inventory', str(INVENTORY),
                            '--output', str(target)],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            data = json.loads(target.read_text(encoding='utf-8'))
        self.assertEqual(set(data['kinds']), set(data['progressions']))
        self.assertEqual(set(data['kinds'].values()), {'array', 'linear'})
        arrays = [ident for ident, kind in data['kinds'].items() if kind == 'array']
        self.assertGreater(len(arrays), 4000)


if __name__ == '__main__':
    unittest.main()
