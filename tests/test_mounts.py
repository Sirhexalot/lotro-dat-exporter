"""Mounts: the directory read, the size pairs and the shape of one mount."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import mounts as mounts_module

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')


class MountsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'mounts-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_mounts.py'),
                            '--client', str(CLIENT), '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            mounts_module.build(raw, work / 'mounts.json')
            payload = json.loads((work / 'mounts.json').read_text(encoding='utf-8'))
        cls.payload = payload
        cls.mounts = payload['mounts']
        cls.by_id = {entry['id']: entry for entry in cls.mounts}

    def test_every_mount_is_one_or_two_skills(self):
        for entry in self.mounts:
            self.assertIn(len(entry['variants']), (1, 2), entry['id'])
            ids = [variant['id'] for variant in entry['variants']]
            self.assertEqual(len(ids), len(set(ids)), entry['id'])
            self.assertEqual(entry['id'], min(ids), entry['id'])

    def test_every_mount_has_three_names(self):
        for entry in self.mounts:
            for language in ('de', 'en', 'fr'):
                self.assertTrue(entry['name'].get(language), (entry['id'], language))

    def test_war_steeds_are_not_collectible_mounts(self):
        self.assertGreater(self.payload['counts']['warsteed_skipped'], 0)
        for entry in self.mounts:
            self.assertFalse((entry['name']['en'] or '').startswith('War-steed'),
                             entry['id'])
            self.assertFalse((entry['name']['en'] or '').startswith('Summon War-steed'),
                             entry['id'])

    def test_a_pair_with_one_name(self):
        # "Steed of Night" exists for both rider sizes under one name; the
        # records differ in model and description, not in name.
        entry = self.by_id[1879190664]
        self.assertEqual(entry['name']['de'], 'Pferd der Nacht')
        self.assertEqual(len(entry['variants']), 2)
        models = {variant['model'] for variant in entry['variants']}
        self.assertEqual(len(models), 2)
        descriptions = {variant['description']['en'] for variant in entry['variants']}
        self.assertEqual(len(descriptions), 2)
        # The name says no size, so none is invented.
        self.assertEqual({variant['size'] for variant in entry['variants']}, {None})

    def test_a_pair_that_names_its_sizes(self):
        entry = self.by_id[1879159976]
        self.assertEqual(entry['name']['en'], 'Springfest Horse')
        sizes = {variant['id']: variant['size'] for variant in entry['variants']}
        self.assertEqual(sorted(sizes.values()), ['horse', 'pony'])
        pony = [variant for variant in entry['variants'] if variant['size'] == 'pony'][0]
        self.assertEqual(pony['name']['de'], 'Frühlingsfest-Pony')

    def test_a_goat_stays_unlabelled(self):
        # The description says "no horse could go"; that is not a size.
        entries = [entry for entry in self.mounts
                   if 'Redhorn-goat' in (entry['name']['en'] or '')]
        self.assertTrue(entries)
        for entry in entries:
            self.assertEqual({variant['size'] for variant in entry['variants']}, {None})

    def test_source_text_is_clean(self):
        for entry in self.mounts:
            self.assertTrue(entry.get('source'), entry['id'])
            for text in entry['source'].values():
                self.assertNotIn('\\q', text, entry['id'])
                self.assertNotIn('[', text, entry['id'])

    def test_retired_mounts_keep_their_flag(self):
        # A retired pair carries the collection's own sentence. Not every hidden
        # entry does: "hidden" is the collection's flag, and a source text can
        # still name an old edition.
        hidden = [entry for entry in self.mounts if entry['hidden']]
        self.assertTrue(hidden)
        self.assertEqual(self.payload['counts']['hidden'], len(hidden))
        retired = [entry for entry in hidden
                   if entry['source']['en'] == 'Not available at this time.']
        self.assertGreater(len(retired), len(hidden) // 2)
        # The old Yule Festival pony pair is retired as a whole.
        self.assertIn(1879344394, {entry['id'] for entry in retired})


if __name__ == '__main__':
    unittest.main()
