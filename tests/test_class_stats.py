"""The neutral class stat contributions must agree with the lore table.

LOTRO Companion writes `statContribs.xml` from the client's class records; this
export reads the same records directly. The advisor only needs the pairs that
name a class's main stat (MIGHT/AGILITY/WILL into physical/tactical mastery),
so the test derives that choice from both files and compares them.
"""
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
DATA = Path.home() / 'Developer/Lotro/lotro-data'
LORE = (Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion'
        / 'app/data/lore/statContribs.xml')
SOURCES = ('MIGHT', 'AGILITY', 'WILL')
TARGETS = ('PHYSICAL_MASTERY', 'TACTICAL_MASTERY')


def main_stat(pairs):
    scores = {}
    for source, target, factor in pairs:
        if source in SOURCES and target in TARGETS:
            scores[source] = scores.get(source, 0.0) + float(factor)
    return max(scores, key=scores.get) if scores else None


class ClassStatsExportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not (DATA / 'classes.json').is_file():
            raise unittest.SkipTest('class export not present')
        cls.work = tempfile.TemporaryDirectory()
        target = Path(cls.work.name) / 'class-stats.json'
        subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_class_stats.py'),
                        '--client', str(CLIENT), '--output', str(target)],
                       check=True, stdout=subprocess.DEVNULL)
        cls.data = json.loads(target.read_text(encoding='utf-8'))

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def test_twelve_classes_and_known_pairs(self):
        self.assertEqual(self.data['count'], 12)
        hunter = self.data['classes']['Hunter']['contributions']
        self.assertIn(['AGILITY', 'PHYSICAL_MASTERY', 3.0], hunter)
        self.assertEqual(main_stat(hunter), 'AGILITY')
        self.assertEqual(main_stat(self.data['classes']['Lore-master']['contributions']),
                         'WILL')

    def test_matches_the_lore_table(self):
        if not LORE.is_file():
            self.skipTest('lore table not present')
        reference = {}
        pairs = {}
        for cls in ET.parse(LORE).getroot().findall('classContribs'):
            name = cls.get('class')
            reference[name] = main_stat([
                (source.get('sourceStat'), target.get('targetStat'),
                 target.get('factor'))
                for source in cls.findall('statContribs')
                for target in source.findall('statContrib')])
            pairs[name] = {
                (source.get('sourceStat'), target.get('targetStat')): float(target.get('factor'))
                for source in cls.findall('statContribs')
                for target in source.findall('statContrib')
                if source.get('sourceStat') in SOURCES
                and target.get('targetStat') in TARGETS}
        ours = {name: main_stat(entry['contributions'])
                for name, entry in self.data['classes'].items()}
        self.assertEqual(ours, reference)
        for name, entry in self.data['classes'].items():
            mine = {(source, target): float(factor)
                    for source, target, factor in entry['contributions']
                    if source in SOURCES and target in TARGETS}
            self.assertEqual(mine, pairs[name], name)


if __name__ == '__main__':
    unittest.main()
