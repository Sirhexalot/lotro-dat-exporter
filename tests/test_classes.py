"""The 12 classes and the derived item enums must match the lore files."""
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from lotro_dat_exporter.catalogue import classes as classes_module

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LIBRARIES = Path('/Users/adrian/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
DATA = Path.home() / 'Developer/Lotro/lotro-data'
LANGUAGES = ('de', 'en', 'fr')


def lore_labels(folder, language):
    path = LORE / 'labels' / language / folder
    if not path.is_file():
        return {}
    return {entry.get('key'): entry.get('value') for entry in ET.parse(path).getroot()}


class ClassesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not LIBRARIES.is_dir() or not (LORE / 'classes.xml').is_file():
            raise unittest.SkipTest('jars or lore not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'classes-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_classes.py'),
                            '--client', str(CLIENT), '--libraries', str(LIBRARIES),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            classes_module.build(raw, work / 'classes.json',
                                 DATA / 'enums' / 'enum-names.json',
                                 DATA / 'traits-raw.json', DATA / 'traits-raw.json',
                                 skills_path=DATA / 'skills.json')
            cls.classes = {str(entry['id']): entry for entry in
                           json.loads((work / 'classes.json').read_text(encoding='utf-8'))['classes']}
            cls.enums = json.loads((work / 'class-enums.json').read_text(encoding='utf-8'))
        cls.reference = {int(entry.get('id')): entry for entry in
                         ET.parse(LORE / 'classes.xml').getroot()}

    def test_attributes_and_texts(self):
        self.assertEqual(len(self.classes), 12)
        self.assertEqual(set(map(int, self.classes)), set(self.reference))
        for ident, element in self.reference.items():
            entry = self.classes[str(ident)]
            self.assertEqual(str(entry['code']), element.get('code'), ident)
            self.assertEqual(entry['key'], element.get('key'), ident)
            self.assertEqual(entry['name']['en'], element.get('name'), ident)
            self.assertEqual(entry['tag'], element.get('tag'), ident)
            self.assertEqual(entry['icon'], int(element.get('iconId')), ident)
            self.assertEqual(entry['small_icon'], int(element.get('smallIconId')), ident)
            self.assertEqual(entry['abbreviation']['en'], element.get('abbreviation'), ident)
            self.assertEqual(entry['description_key'], element.get('description'), ident)
            self.assertEqual(entry['trait_tree_id'], int(element.get('traitTreeID')), ident)
            labels = lore_labels('classes.xml', 'en')
            self.assertEqual(entry['description']['en'],
                             labels.get(element.get('description')), ident)
            self.assertEqual(entry['tactical_dps_stat_name']['en'],
                             element.get('tacticalDpsStatName'), ident)

    def test_proficiencies_and_lists(self):
        for ident, element in self.reference.items():
            entry = self.classes[str(ident)]
            proficiencies = element.find('proficiencies')
            if proficiencies is not None:
                self.assertEqual(entry['armour_type_for_mitigations'],
                                 proficiencies.get('armourTypeForMitigations'), ident)
                dual = proficiencies.get('minLevelForDualWield')
                self.assertEqual(entry['min_level_for_dual_wield'],
                                 int(dual) if dual else None, ident)
                self.assertEqual([(weapon['type'], weapon['level']) for weapon in entry['weapons']],
                                 [(weapon.get('type'), int(weapon.get('level')))
                                  for weapon in proficiencies.findall('weapon')], ident)
                self.assertEqual([(armour['type'], armour['level']) for armour in entry['armour']],
                                 [(armour.get('type'), int(armour.get('level')))
                                  for armour in proficiencies.findall('armour')], ident)
            self.assertEqual([(trait['id'], trait['level']) for trait in entry['traits']],
                             [(int(trait.get('traitId')), int(trait.get('minLevel')))
                              for trait in element.findall('classTrait')], ident)
            self.assertEqual([(skill['id'], skill['level']) for skill in entry['skills']],
                             [(int(skill.get('skillId')), int(skill.get('minLevel')))
                              for skill in element.findall('classSkill')], ident)
            self.assertEqual([(skill.get('name') or {}).get('en', '')
                              for skill in entry['skills']],
                             [skill.get('skillName') or ''
                              for skill in element.findall('classSkill')], ident)

    def test_derived_enums(self):
        for kind, name in (('armour_type', 'ArmourType'), ('weapon_type', 'WeaponType'),
                           ('damage_type', 'DamageType')):
            reference = {int(entry.get('code')): entry for entry in
                         ET.parse(LORE / 'enums' / (name + '.xml')).getroot()}
            ours = {entry['code']: entry for entry in self.enums[kind]}
            self.assertEqual(set(ours), set(reference), kind)
            labels = {lang: lore_labels('enum-' + name + '.xml', lang) for lang in LANGUAGES}
            for code, element in reference.items():
                self.assertEqual(ours[code]['key'], element.get('key'), '%s/%s' % (kind, code))
                for lang in LANGUAGES:
                    expected = labels[lang].get(element.get('name'), element.get('name'))
                    self.assertEqual(ours[code]['names'][lang], expected,
                                     '%s/%s/%s' % (kind, code, lang))


if __name__ == '__main__':
    unittest.main()
