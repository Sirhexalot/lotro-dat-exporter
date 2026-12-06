"""The export runs on Python alone: same counts, no compiler, no jars."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
SAMPLE = HERE / 'tests' / 'fixtures' / 'sample-ids.txt'


class PythonExportTest(unittest.TestCase):
    def test_sample_export_without_java(self):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            self.skipTest('LOTRO client not installed')
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'out'
            result = subprocess.run(
                [sys.executable, str(HERE / 'exporters' / 'export_sources.py'),
                 '--client', str(CLIENT),
                 '--ids', str(SAMPLE),
                 '--languages', 'de',
                 '--output', str(output)],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((output / 'manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(manifest['backend'], 'python-dat')
            self.assertEqual(manifest['counts']['quests'], 2)
            self.assertEqual(manifest['counts']['deeds'], 2)
            self.assertEqual(manifest['errors'], 0)
            self.assertEqual(manifest['records_received'], 4)
            self.assertTrue((output / 'raw.jsonl').is_file())
            self.assertTrue((output / 'texts_de.json').is_file())


if __name__ == '__main__':
    unittest.main()
