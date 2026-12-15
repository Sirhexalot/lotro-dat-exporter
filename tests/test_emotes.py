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
        self.assertEqual(self.payload['counts']['with_messages'], 276)
        for entry in self.payload['emotes'].values():
            self.assertTrue(entry['description'].get('de'), entry['id'])

    def test_chat_messages_are_kept_per_person_and_target(self):
        entry = self.payload['emotes']['70005C61']
        self.assertIn('You hug yourself', entry['first_person']['en'])
        self.assertIn('${NAME}', entry['third_person']['en'])
        self.assertIn('${TARGETNAME}', entry['first_person_target']['en'])
        self.assertIn('${NAME}', entry['third_person_target']['en'])
        self.assertTrue(all(entry[key].get('de') for key in
                            ('first_person', 'third_person',
                             'first_person_target', 'third_person_target')))

    def test_hidden_and_store_come_from_the_emote_record(self):
        counts = self.payload['counts']
        self.assertEqual(counts['hidden'], 25)
        self.assertEqual(counts['store'], 67)
        self.assertEqual(counts['store_exclusive'], 43)
        hidden = self.payload['emotes']['700117FB']  # taunt, Monsterplay only
        self.assertIs(hidden.get('hidden'), True)
        self.assertNotIn('store', hidden)
        store = self.payload['emotes']['70005C77']  # firebreath, hidden deed or Store
        self.assertIs(store.get('store'), True)
        self.assertNotIn('hidden', store)
        exclusive = self.payload['emotes']['7000EE64']  # feather
        self.assertIs(exclusive.get('store'), True)
        self.assertIs(exclusive.get('store_exclusive'), True)
        agree = self.payload['emotes']['7000B309']
        for key in ('hidden', 'store', 'store_exclusive'):
            self.assertNotIn(key, agree)


if __name__ == '__main__':
    unittest.main()
