"""Quest giver names against the client records."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
DATA = Path.home() / 'Developer/Lotro/lotro-data'


class QuestGiverTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_general.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        quests = DATA / 'full-dat-en-de-fr-2026-11-03' / 'quests.json'
        if not quests.is_file():
            raise unittest.SkipTest('neutral quest export not present')
        cls.work = tempfile.TemporaryDirectory()
        target = Path(cls.work.name) / 'quest-giver-names.json'
        subprocess.run([sys.executable,
                        str(HERE / 'exporters' / 'export_quest_givers.py'),
                        '--client', str(CLIENT), '--quests', str(quests),
                        '--output', str(target)],
                       check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
        cls.givers = json.loads(target.read_text(encoding='utf-8'))['givers']

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def test_every_giver_has_three_names(self):
        self.assertGreaterEqual(len(self.givers), 5000)
        incomplete = [ident for ident, entry in self.givers.items()
                      if len(entry.get('name') or {}) < 3]
        self.assertEqual(incomplete[:5], [])

    def test_npc_carries_gender_and_title(self):
        with_title = [entry for entry in self.givers.values()
                      if entry.get('title')]
        self.assertGreater(len(with_title), 1000)
        with_gender = [entry for entry in self.givers.values()
                       if entry.get('gender')]
        self.assertGreater(len(with_gender), 2000)


if __name__ == '__main__':
    unittest.main()
