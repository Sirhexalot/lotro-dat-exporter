"""Emotes: all 276 client records with command, source and flags."""
import json
import unittest
from pathlib import Path

from llb.catalogue import emotes

DATA = Path.home() / 'Developer/Lotro/lotro-data'
RAW = DATA / 'emotes-raw.json'


class EmoteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not RAW.is_file():
            raise unittest.SkipTest('emotes-raw.json not exported')
        cls.payload = emotes.build(RAW)

    def test_all_records_with_command(self):
        self.assertEqual(self.payload['count'], 276)
        self.assertEqual(self.payload['counts']['with_command'], 276)

    def test_a_known_emote(self):
        entry = self.payload['emotes']['7000B309']
        self.assertEqual(entry['command'], 'agree')
        self.assertIn('agree', entry['description']['en'])
        self.assertTrue(entry['mounted'])
        self.assertNotIn('must_be_granted', entry)

    def test_flags_come_from_the_client(self):
        self.assertEqual(self.payload['counts']['granted'], 147)
        self.assertEqual(self.payload['counts']['mounted'], 121)
        for entry in self.payload['emotes'].values():
            self.assertTrue(entry['description'].get('de'), entry['id'])


if __name__ == '__main__':
    unittest.main()
