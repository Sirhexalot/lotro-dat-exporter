"""The item export must run from the neutral catalogue alone.

The old path mixed the client DAT with Companion's lore directory. This test
pins the separation down twice: the script must not mention any lore file, and
a real (short) run must produce items.json without one.
"""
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


class NeutralItemExportTest(unittest.TestCase):
    def test_the_script_reads_no_lore_file(self):
        source = (HERE / 'exporters' / 'export_items.py').read_text(encoding='utf-8')
        code = '\n'.join(line for line in source.splitlines()
                         if not line.lstrip().startswith('#'))
        self.assertNotIn('--lore', code)
        self.assertNotIn('items.xml', code)
        self.assertNotIn('sets.xml', code)
        self.assertNotIn('stats.xml', code)
        self.assertNotIn('progressions.xml', code)
        self.assertEqual(re.findall(r"labels\s*/", code), [])

    def test_a_short_run_needs_only_the_neutral_inputs(self):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            self.skipTest('LOTRO client not installed')
        required = [DATA / 'items-meta.json', DATA / 'item-sets.json',
                    DATA / 'progressions.json', DATA / 'stats.json']
        if not LIBRARIES.is_dir() or not all(path.is_file() for path in required):
            self.skipTest('jars or neutral inputs not present')
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'items'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_items.py'),
                            '--client', str(CLIENT), '--libraries', str(LIBRARIES),
                            '--inventory', str(INVENTORY), '--limit', '40',
                            '--output', str(target)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            payload = json.loads((target / 'items.json').read_text(encoding='utf-8'))
        self.assertTrue(payload['items'])
        self.assertEqual(payload['manifest']['item_ids'], len(payload['items']))
        self.assertIn('item_meta', payload['manifest'])
        self.assertNotIn('lore', payload['manifest'])
        sample = next(iter(payload['items'].values()))
        self.assertIn('val', sample)
        self.assertIn('iclass', sample)
        self.assertIn('icb', sample)


if __name__ == '__main__':
    unittest.main()
