"""The client traits and trait trees must match the lore files field by field."""
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from lotro_dat_exporter.catalogue import traits as traits_module

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LIBRARIES = Path('/Users/adrian/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
DATA = Path.home() / 'Developer/Lotro/lotro-data'

# One French name lost a leading no-break space in the client text.
FR_NAME_DRIFT = {'1879054124'}


def number(value):
    return int(value) if value is not None else None


class TraitsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not LIBRARIES.is_dir() or not (LORE / 'traits.xml').is_file():
            raise unittest.SkipTest('jars or lore not present')
        if not (DATA / 'enums' / 'enum-names.json').is_file():
            raise unittest.SkipTest('enum reference not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'traits-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_traits.py'),
                            '--client', str(CLIENT), '--libraries', str(LIBRARIES),
                            '--inventory', str(DATA / 'full-dat-en-de-fr-2026-11-03' / 'inventory.tsv'),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            traits_module.build(raw, DATA / 'enums' / 'enum-names.json',
                                work / 'traits.json', work / 'trait-trees.json',
                                skills_path=DATA / 'skills.json',
                                effects_path=DATA / 'effects.json')
            cls.traits = {str(entry['id']): entry for entry in
                          json.loads((work / 'traits.json').read_text(encoding='utf-8'))['traits']}
            cls.trees = {str(entry['id']): entry for entry in
                         json.loads((work / 'trait-trees.json').read_text(encoding='utf-8'))['trees']}

    def test_trait_attributes(self):
        root = ET.parse(LORE / 'traits.xml').getroot()
        self.assertEqual(len(root), 3929)
        self.assertEqual(len(self.traits), 3929)
        for entry in root:
            ident = entry.get('identifier')
            trait = self.traits[ident]
            attributes = entry.attrib
            self.assertEqual(trait['name']['en'], attributes.get('name'), ident)
            self.assertEqual(trait['icon'], number(attributes.get('iconId')), ident)
            self.assertEqual(trait['static_icon_overlay'],
                             number(attributes.get('staticIconOverlayId')), ident)
            self.assertEqual(trait['rank_overlay_progression'],
                             number(attributes.get('rankOverlayProgression')), ident)
            self.assertEqual(trait['point_cost_progression'],
                             number(attributes.get('pointCostProgression')), ident)
            self.assertEqual(trait['min_level'], number(attributes.get('minLevel')) or 1, ident)
            self.assertEqual(trait['tiers'], number(attributes.get('tiers')), ident)
            self.assertEqual(trait['tier_property'], attributes.get('tierProperty'), ident)
            self.assertEqual(trait['category'], number(attributes.get('category')), ident)
            self.assertEqual(trait['nature'], number(attributes.get('nature')), ident)
            self.assertEqual(trait['sub_category'], number(attributes.get('subCategory')), ident)
            self.assertEqual(trait['cosmetic'], attributes.get('cosmetic') == 'true', ident)
            self.assertEqual(trait.get('key'), attributes.get('key'), ident)
            self.assertEqual([(str(group['code']), group['name']) for group in trait['groups']],
                             [(group.get('code'), group.get('name'))
                              for group in entry.findall('group')], ident)
            self.assertEqual([(str(skill['id']), str(skill['rank'])) for skill in trait['skills']],
                             [(skill.get('id'), skill.get('rank') or '0')
                              for skill in entry.findall('skill')], ident)
            self.assertEqual([(str(effect['id']), str(effect['rank'])) for effect in trait['effects']],
                             [(effect.get('id'), effect.get('rank') or '1')
                              for effect in entry.findall('effect')], ident)
            self.assertEqual([str(generator['id']) for generator in trait['effect_generators']],
                             [generator.get('id') for generator in entry.findall('effectGenerator')],
                             ident)
            for tag, field in (('skill', 'skills'), ('effect', 'effects'),
                               ('effectGenerator', 'effect_generators')):
                self.assertEqual(
                    [(str(row['id']), (row.get('name') or {}).get('en') or '')
                     for row in trait[field]],
                    [(row.get('id'), row.get('name') or '')
                     for row in entry.findall(tag)], ident)

    def test_trait_texts(self):
        root = ET.parse(LORE / 'traits.xml').getroot()
        for lang in ('de', 'en', 'fr'):
            labels = {label.get('key'): label.get('value') for label in
                      ET.parse(LORE / 'labels' / lang / 'traits.xml').getroot()}
            for entry in root:
                ident = entry.get('identifier')
                trait = self.traits[ident]
                if ident in labels and ident not in FR_NAME_DRIFT:
                    self.assertEqual(trait['name'][lang], labels[ident], '%s/%s' % (lang, ident))
                for attribute, field in (('description', 'description'), ('tooltip', 'tooltip')):
                    key = entry.get(attribute)
                    if not key or key not in labels:
                        continue
                    expected = labels[key] or None
                    self.assertEqual(trait[field][lang], expected,
                                     '%s/%s/%s' % (lang, ident, attribute))

    def test_trait_trees(self):
        root = ET.parse(LORE / 'traitTrees.xml').getroot()
        self.assertEqual(len(root), 17)
        self.assertEqual(len(self.trees), 17)
        for entry in root:
            ident = entry.get('id')
            tree = self.trees[ident]
            self.assertEqual(str(tree['type_code']), entry.get('code'), ident)
            self.assertEqual(tree['type']['en'], entry.get('key'), ident)
            branches = entry.findall('traitTreeBranch')
            self.assertEqual(len(branches), len(tree['branches']), ident)
            for xml_branch, branch in zip(branches, tree['branches']):
                self.assertEqual(str(branch['code']), xml_branch.get('code'), ident)
                self.assertEqual(branch['name']['en'], xml_branch.get('name'), ident)
                self.assertEqual(not branch['enabled'], xml_branch.get('enabled') == 'false', ident)
                main = str(branch['main_trait']) if branch['main_trait'] else None
                self.assertEqual(main, xml_branch.get('mainTraitId'), ident)
                self.assertEqual([(str(step['points']), str(step['trait']))
                                  for step in branch['progression']],
                                 [(step.get('nbPoints'), step.get('traitId'))
                                  for step in xml_branch.findall('progression/step')], ident)
                self.assertEqual([(cell['id'], str(cell['trait']),
                                   [(dep['cell'], str(dep['rank'])) for dep in cell['dependencies']])
                                  for cell in branch['cells']],
                                 [(cell.get('id'), cell.get('traitId'),
                                   [(dep.get('cellId'), dep.get('rank'))
                                    for dep in cell.findall('cellDependency')])
                                  for cell in xml_branch.findall('cells/cell')], ident)

    def test_branch_texts(self):
        root = ET.parse(LORE / 'traitTrees.xml').getroot()
        for lang in ('de', 'en', 'fr'):
            labels = {label.get('key'): label.get('value') for label in
                      ET.parse(LORE / 'labels' / lang / 'traitTrees.xml').getroot()}
            for entry in root:
                tree = self.trees[entry.get('id')]
                for xml_branch, branch in zip(entry.findall('traitTreeBranch'),
                                              tree['branches']):
                    key = xml_branch.get('description')
                    if not key or key not in labels:
                        continue
                    self.assertEqual(branch['description'][lang], labels[key],
                                     '%s/%s/%s' % (lang, entry.get('id'), xml_branch.get('code')))


if __name__ == '__main__':
    unittest.main()
