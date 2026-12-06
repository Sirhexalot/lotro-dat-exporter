"""Deed class and race requirements against Companion's deed file."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LORE = (Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion'
        / 'app/data/lore')
DATA = Path.home() / 'Developer/Lotro/lotro-data'


class DeedRequirementTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        cls.work = tempfile.TemporaryDirectory()
        target = Path(cls.work.name) / 'deed-requirements.json'
        subprocess.run([sys.executable,
                        str(HERE / 'exporters' / 'export_deed_requirements.py'),
                        '--client', str(CLIENT), '--output', str(target)],
                       check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
        data = json.loads(target.read_text(encoding='utf-8'))
        cls.deeds = data['deeds']
        cls.classes = {str(entry['code']): entry['key']
                       for entry in json.loads(
                           (DATA / 'classes.json').read_text(encoding='utf-8'))['classes']
                       if entry.get('code')}
        cls.races = {23: 'man', 65: 'elf', 73: 'dwarf', 81: 'hobbit',
                     114: 'beorning', 117: 'highelf', 120: 'stoutaxedwarf',
                     125: 'riverhobbit'}

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def test_every_class_has_deeds(self):
        classes = {entry.get('class') for entry in self.deeds.values()
                   if entry.get('class')}
        self.assertEqual(len(classes), 12)
        self.assertGreaterEqual(len(self.deeds), 520)

    def test_reference_deeds_match(self):
        path = LORE / 'deeds.xml'
        if not path.is_file():
            self.skipTest('deeds.xml not present')
        checked = 0
        for match in re.finditer(r'<deed ([^>]*)>', path.read_text(encoding='utf-8')):
            attributes = dict(re.findall(r'(\w+)="([^"]*)"', match.group(1)))
            entry = self.deeds.get('%08X' % int(attributes['id']))
            if entry is None:
                continue
            checked += 1
            if attributes.get('requiredClass'):
                self.assertEqual(
                    self.classes.get(str(entry.get('class')), ''),
                    attributes['requiredClass'], attributes['id'])
            if attributes.get('requiredRace'):
                self.assertEqual(
                    self.races.get(entry.get('race'), ''), attributes['requiredRace'],
                    attributes['id'])
        self.assertGreater(checked, 500)


if __name__ == '__main__':
    unittest.main()
