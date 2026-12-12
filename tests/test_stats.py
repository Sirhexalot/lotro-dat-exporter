"""The client stats must match the lore file field by field."""
import html
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import stats

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LIBRARIES = Path('/Users/adrian/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'

# The client split the old combined stat 268466306 ("The Tempest and Reprisal
# Damage") into "The Tempest Damage" plus the new 268466492 "Reprisal Damage",
# and dropped the "Tactical Exposure" half of 268466338's German and French
# label. Both changes came after the lore file of 2026-11-01.
DRIFT = {'268466306', '268466338'}


class StatsTest(unittest.TestCase):
    def test_matches_the_lore_file(self):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            self.skipTest('LOTRO client not installed')
        if not LIBRARIES.is_dir() or not (LORE / 'stats.xml').is_file():
            self.skipTest('jars or lore not present')
        with tempfile.TemporaryDirectory() as folder:
            raw = Path(folder) / 'stats-raw.jsonl'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_stats.py'),
                            '--client', str(CLIENT), '--libraries', str(LIBRARIES),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            neutral = stats.build(raw, Path(folder) / 'stats.json')['stats']
        reference = {}
        for match in re.finditer(r'<stat\b([^>]*)/>',
                                 (LORE / 'stats.xml').read_text(encoding='utf-8')):
            attrs = dict(re.findall(r'(\w+)="([^"]*)"', match.group(1)))
            reference[attrs['id']] = attrs
        by_id = {str(entry['id']): entry for entry in neutral}
        self.assertEqual(len(by_id), 5303)
        for ident, attrs in reference.items():
            entry = by_id[ident]
            self.assertEqual(entry['key'], attrs.get('key'), ident)
            self.assertEqual(entry.get('legacy_key'), attrs.get('legacyKey'), ident)
            self.assertEqual(entry.get('legacy_name'), attrs.get('legacyName'), ident)
            if ident not in DRIFT:
                self.assertEqual((entry.get('names') or {}).get('en'),
                                 html.unescape(attrs.get('name') or '') or None, ident)
            expected_type = None if entry['type'] == 'FLOAT' else entry['type']
            self.assertEqual(attrs.get('type'), expected_type, ident)
            index = entry.get('index')
            self.assertEqual(attrs.get('index'), str(index) if index is not None else None, ident)
            self.assertEqual(attrs.get('isPercentage'),
                             'true' if entry['percentage'] else None, ident)
        for lang in ('en', 'fr'):
            labels = dict(re.findall(r'<label key="(-?\d+)" value="([^"]*)"',
                                     (LORE / 'labels' / lang / 'stats.xml').read_text(encoding='utf-8')))
            for ident, text in labels.items():
                if ident in by_id and ident not in DRIFT:
                    self.assertEqual((by_id[ident].get('names') or {}).get(lang),
                                     html.unescape(text), '%s/%s' % (lang, ident))
        de_labels = dict(re.findall(r'<label key="(-?\d+)" value="([^"]*)"',
                                    (LORE / 'labels/de/stats.xml').read_text(encoding='utf-8')))
        drift = [ident for ident, text in de_labels.items()
                 if ident in by_id and ident not in DRIFT
                 and (by_id[ident].get('names') or {}).get('de') != html.unescape(text)]
        self.assertEqual(drift, [], 'German labels differ: %s' % drift[:3])


if __name__ == '__main__':
    unittest.main()
