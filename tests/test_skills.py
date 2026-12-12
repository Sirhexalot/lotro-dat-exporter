"""Skills: names, descriptions, icons, categories and their kind."""
import html
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import skills as skills_module

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
DATA = Path.home() / 'Developer/Lotro/lotro-data'
INVENTORY = DATA / 'full-dat-en-de-fr-2026-11-03/inventory.tsv'

# The client dropped two skills the lore file still has; one skill description
# was rewritten in all three languages after the lore file was generated:
# 1879532416 (Têtikir Guidance) now raises "the potency of your next five
# skills" instead of the critical damage of the next five critical hits.
GONE = {'1879534307', '1879534313'}
NEWER = {'1879411297'}
DESCRIPTION_DRIFT = {'1879532416'}


class SkillsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not INVENTORY.is_file() or not (LORE / 'skills.xml').is_file():
            raise unittest.SkipTest('inventory or lore not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'skills-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_skills.py'),
                            '--client', str(CLIENT), '--inventory', str(INVENTORY),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            skills_module.build(raw, DATA / 'enums' / 'enum-names.json',
                                work / 'skills.json')
            cls.skills = {str(entry['id']): entry for entry in
                          json.loads((work / 'skills.json').read_text(encoding='utf-8'))['skills']}
        text = (LORE / 'skills.xml').read_text(encoding='utf-8')
        cls.rows = []
        for match in re.finditer(r'<(skill|travelSkill|mount|pet)\b([^>]*)>', text):
            attrs = dict(re.findall(r'(\w+)="([^"]*)"', match.group(2)))
            if 'identifier' in attrs:
                cls.rows.append((match.group(1), attrs))

    def test_ids(self):
        self.assertEqual(len(self.skills), 13620)
        identifiers = {attrs['identifier'] for _, attrs in self.rows}
        self.assertEqual(identifiers - set(self.skills), GONE)
        self.assertEqual(set(self.skills) - identifiers, NEWER)

    def test_names_icons_categories(self):
        for tag, attrs in self.rows:
            entry = self.skills.get(attrs['identifier'])
            if entry is None:
                continue
            ident = attrs['identifier']
            self.assertEqual(entry['name']['en'], html.unescape(attrs.get('name') or ''), ident)
            self.assertEqual(str(entry['icon']), attrs.get('iconId'), ident)
            expected = attrs.get('category')
            self.assertEqual(str(entry['category']) if entry['category'] is not None else None,
                             expected, ident)
            expected_kind = {'travelSkill': 'travel', 'mount': 'mount',
                             'pet': 'pet'}.get(tag, 'skill')
            self.assertEqual(entry['kind'], expected_kind, ident)

    def test_descriptions(self):
        for lang in ('de', 'en', 'fr'):
            path = LORE / 'labels' / lang / 'skills.xml'
            if not path.is_file():
                continue
            labels = {}
            for line in path.read_text(encoding='utf-8').splitlines():
                match = re.match(r'<label key="([^"]+)" value="([^"]*)"', line)
                if match:
                    labels[match.group(1)] = match.group(2)
            for _, attrs in self.rows:
                entry = self.skills.get(attrs['identifier'])
                key = attrs.get('description')
                if entry is None or not key or key not in labels:
                    continue
                if attrs['identifier'] in DESCRIPTION_DRIFT:
                    continue
                self.assertEqual(entry['description'][lang], html.unescape(labels[key]),
                                 '%s/%s' % (lang, attrs['identifier']))

    def test_known_skill(self):
        entry = self.skills['1879064385']
        self.assertEqual(entry['name']['de'], 'Führer zu Thorins Halle')
        self.assertEqual(entry['kind'], 'travel')
        self.assertEqual(entry['category'], 102)
        self.assertEqual(entry['category_name']['en'], 'Travel Skills:')


if __name__ == '__main__':
    unittest.main()
