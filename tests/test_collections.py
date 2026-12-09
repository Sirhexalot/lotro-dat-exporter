"""Collections: the directory read, the pieces, the titles and the races."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import collections as collections_module

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
DATA = Path.home() / 'Developer/Lotro/lotro-data'


class CollectionsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'collections-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_collections.py'),
                            '--client', str(CLIENT), '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            collections_module.build(raw, DATA / 'titles-raw.json',
                                     work / 'collections.json')
            payload = json.loads((work / 'collections.json').read_text(encoding='utf-8'))
        cls.payload = payload
        cls.collections = payload['collections']
        cls.by_name = {}
        for entry in cls.collections:
            cls.by_name.setdefault(entry['name']['en'], []).append(entry)

    def test_directory_membership(self):
        self.assertEqual(self.payload['count'], 29)
        counts = self.payload['counts']
        self.assertEqual(counts['mounts'], 22)
        self.assertEqual(counts['pets'], 7)
        self.assertEqual(counts['pieces'], sum(len(entry['pieces'])
                                               for entry in self.collections))

    def test_every_set_has_three_names_and_a_tab(self):
        for entry in self.collections:
            for language in ('de', 'en', 'fr'):
                self.assertTrue(entry['name'].get(language), (entry['id'], language))
            self.assertIn(entry['tab'], ('mounts', 'pets'))

    def test_pieces_are_distinct_skill_ids(self):
        for entry in self.collections:
            self.assertTrue(entry['pieces'], entry['id'])
            self.assertEqual(len(entry['pieces']), len(set(entry['pieces'])), entry['id'])

    def test_the_mount_set_and_its_size_pair(self):
        # "Spring in Your Step" exists once per rider size: same name, one for
        # the small races, one for the tall ones.
        sets = self.by_name['Spring in Your Step']
        self.assertEqual(len(sets), 2)
        races = {tuple(entry['races']) for entry in sets}
        self.assertEqual(races, {('hobbit', 'dwarf'),
                                 ('man', 'elf', 'beorning', 'high-elf')})
        small = [entry for entry in sets
                 if entry['races'] == ['hobbit', 'dwarf']][0]
        self.assertEqual(small['name']['de'], 'Beschwingter Gang')
        self.assertEqual(len(small['pieces']), 4)
        self.assertIn(1879160011, small['pieces'])  # Springfest Pony

    def test_titles_render_from_the_template(self):
        sets = self.by_name['Spring in Your Step']
        titles = {entry['titles'][0]['en'] for entry in sets}
        self.assertEqual(titles, {'Spring in His / Her step'})
        grim = self.by_name['Grim Friends'][0]
        self.assertEqual(grim['titles'][0]['de'], 'Freund / Freundin düsterer Kumpanen')

    def test_sets_without_a_title(self):
        # Festliche Rösser 2015 has none, on the panel and here.
        untitled = [entry for entry in self.collections
                    if entry['name']['en'] == '2015 Festival Steeds']
        self.assertEqual(len(untitled), 2)
        for entry in untitled:
            self.assertNotIn('titles', entry)

    def test_races_use_the_client_codes(self):
        for entry in self.collections:
            for race in entry.get('races') or []:
                self.assertIn(race, ('man', 'elf', 'dwarf', 'hobbit',
                                     'beorning', 'high-elf', 'stout-axe', 'river-hobbit'),
                              (entry['id'], race))

    def test_counts_match_the_list(self):
        counts = self.payload['counts']
        self.assertEqual(counts['collections'], len(self.collections))
        self.assertEqual(counts['titled'],
                         sum(1 for entry in self.collections if entry.get('titles')))


if __name__ == '__main__':
    unittest.main()
