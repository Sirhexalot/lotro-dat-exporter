"""Reputation modifiers: the client's standing bonus per faction.

The property is named "account modifier"; the data is a VIP-exclusive bonus
that steps with the reputation tier. The checks pin that shape, not a label.
"""
import json
import unittest
from pathlib import Path

from llb.catalogue import reputation_modifiers

DATA = Path.home() / 'Developer/Lotro/lotro-data'
RAW = DATA / 'reputation-modifiers-raw.json'


class ReputationModifierTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not RAW.is_file():
            raise unittest.SkipTest('reputation-modifiers-raw.json not exported')
        cls.payload = reputation_modifiers.build(RAW)

    def test_every_modifier_and_link_is_there(self):
        self.assertEqual(self.payload['count'], 69)
        self.assertEqual(self.payload['counts']['linked_factions'], 69)
        for faction, link in self.payload['factions'].items():
            self.assertIn('%08X' % link['modifier'], self.payload['modifiers'], faction)

    def test_a_modifier_names_its_tiers(self):
        entry = self.payload['modifiers']['7006EE31']
        self.assertEqual(entry['name']['en'], 'Favoured Standing: Algraig, Men of Enedwaith')
        self.assertEqual(entry['tiers'], [{'tier': 5, 'modifier': 0.1},
                                          {'tier': 6, 'modifier': 0.175},
                                          {'tier': 7, 'modifier': 0.25}])
        self.assertTrue(entry['vip_exclusive'])

    def test_all_entries_are_vip_exclusive_and_named(self):
        for ident, entry in self.payload['modifiers'].items():
            self.assertTrue(entry.get('vip_exclusive'), ident)
            self.assertTrue(entry['name'].get('de'), ident)
            self.assertTrue(entry.get('tiers'), ident)
            for row in entry['tiers']:
                self.assertGreater(row['tier'], 0)
                self.assertNotEqual(row['modifier'], 0)


if __name__ == '__main__':
    unittest.main()
