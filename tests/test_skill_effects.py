"""Skill effects: the travel skills' effect id and name against skills.xml."""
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
ENUMS = DATA / 'enums' / 'enum-names.json'


class SkillEffectsTest(unittest.TestCase):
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
            skills_module.build(raw, ENUMS, work / 'skills.json')
            effects_path = work / 'skill-effects.json'
            subprocess.run([sys.executable,
                            str(HERE / 'exporters' / 'export_skill_effects.py'),
                            '--client', str(CLIENT),
                            '--skills', str(work / 'skills.json'),
                            '--output', str(effects_path)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            payload = json.loads((work / 'skills.json').read_text(encoding='utf-8'))
            effects = json.loads(effects_path.read_text(encoding='utf-8'))
        cls.skills = {entry['id']: entry for entry in payload['skills']}
        cls.effects = {entry['id']: entry for entry in effects['effects'].values()}
        cls.text = (LORE / 'skills.xml').read_text(encoding='utf-8')

    def test_travel_skills_name_their_effect(self):
        checked = 0
        for match in re.finditer(r'<travelSkill identifier="(\d+)"[^>]*>(.*?)</travelSkill>',
                                 self.text, re.S):
            ident, body = int(match.group(1)), match.group(2)
            skill = self.skills.get(ident)
            if skill is None:
                continue
            effect = re.search(r'<effect id="(\d+)" name="([^"]*)"', body)
            if effect is None:
                continue
            checked += 1
            self.assertIn(int(effect.group(1)), skill.get('effects') or [], ident)
            entry = self.effects[int(effect.group(1))]
            self.assertEqual((entry['name'] or {}).get('en'), effect.group(2), ident)
        self.assertEqual(checked, 289)

    def test_effects_cover_the_skills(self):
        applied = {effect for skill in self.skills.values()
                   for effect in skill.get('effects') or []}
        self.assertEqual(applied - set(self.effects), set())
        self.assertGreater(len(applied), 9000)


if __name__ == '__main__':
    unittest.main()
