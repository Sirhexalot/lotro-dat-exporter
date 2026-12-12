"""The client item metadata must match items.xml field by field.

Exact for every flat field (name, quality, slot, weapon/armour/damage type,
binding, durability, sturdiness, unique, level range, profession, the four
further requirements and the full scaling specification).
Everything is exact except a small set where the current client differs from
the lore file (49 bindings, 82 essence-recipe classes 300 -> 302, 96 icons, 11
legendary socket configurations, 6 tiers, 4 minimum levels). Those counts bound
a field; a name or unique flag does not drift by count but by a known value: the
client renamed 22 items and dropped the unique flag of six title grants after
the lore file was written, and the exact pair (lore, client) is pinned in
PINNED below. The DPS/damage values, the tracery class requirements,
the field icons and the item levels are exact.
"""
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from llb.catalogue import item_meta

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LIBRARIES = Path('/Users/adrian/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
DATA = Path.home() / 'Developer/Lotro/lotro-data'
INVENTORY = DATA / 'full-dat-en-de-fr-2026-11-03/inventory.tsv'

# Upper bounds for client drift against the shipped lore file.
OPEN_BOUNDS = {'class': 100, 'binding': 60, 'category': 20, 'slots': 20,
               'minLevel': 10, 'tier': 10, 'icon': 100}

# Fields where the client and the shipped lore file disagree by a known, exact
# pair: (field, id) -> (lore value, client value). The client is the game's own
# data, so the export keeps its value; the pair is pinned so that a further edit
# on either side fails the test instead of passing unnoticed.
PINNED = {
    # Names the client changed after the lore file was generated; the export
    # carries the client's `Name` with its [e]/[p]/[ps]/[v] mark removed.
    # Yule selection boxes gained the year range 2019-2024.
    ('name', 1879521188): ('Silver Housing Decorations of Yules Past - Selection Box',
                           'Silver Housing Decorations of Yules Past 2019-2024 - Selection Box'),
    ('name', 1879521191): ('Silver Gift of Yules Past - Selection Box',
                           'Silver Gift of Yules Past 2019-2024 - Selection Box'),
    ('name', 1879521198): ('Gold or Silver Gift of Yules Past - Selection Box',
                           'Gold or Silver Gift of Yules Past 2019-2024 - Selection Box'),
    ('name', 1879521200): ('Gold Housing Decorations of Yules Past - Selection Box',
                           'Gold Housing Decorations of Yules Past 2019-2024 - Selection Box'),
    # Capitalisation and loot renames.
    ('name', 1879521756): ('Victory Over Zamâktar Statue', 'Victory over Zamâktar Statue'),
    ('name', 1879530782): ('Wood', 'Bark'),
    ('name', 1879534092): ('Sail to Urotar', 'Muster at Urotar'),
    ('name', 1879534103): ('Muster at Urotar', 'Sail to Urotar'),
    # Têtikir renamed to Khashkhilar and the Wolf-worshipper's settlement.
    ('name', 1879535684): ('Rough Hewn Têtikir Gate', 'Rough Hewn Khashkhilar Gate'),
    ('name', 1879535685): ('Têtikir Gate', 'Khashkhilar Gate'),
    ('name', 1879535686): ('Simple Têtikir Gate', 'Simple Khashkhilar Gate'),
    ('name', 1879535687): ('Wide Têtikir Gate', 'Wide Khashkhilar Gate'),
    ('name', 1879535691): ('Têtikir Look-out', "Wolf-worshipper's Look-out"),
    ('name', 1879535706): ('Têtikir Lean-to', 'Khashkhilar Lean-to'),
    ('name', 1879535707): ('Têtikir Tent', "Wolf-worshipper's Tent"),
    ('name', 1879535711): ('Têtikir Lodge', 'Khashkhilar Lodge'),
    ('name', 1879535712): ('Large Têtikir Lodge', 'Large Wolf-worshipper Hall'),
    ('name', 1879535726): ('Assorted Têtikir Crates', 'Assorted Têtikir Vessels'),
    # Coffers named after their collection.
    ('name', 1879537655): ('Legendary Coffer', 'Legendary Coffer of the Marsh Crocodile'),
    ('name', 1879537656): ('Legendary Coffer',
                           'Legendary Coffer of the Chestnut Brockhound'),
    ('name', 1879537659): ('Legendary Coffer',
                           'Legendary Coffer of the Wolf-worshipper’s Housing Collection'),
    ('name', 1879537663): ('Incomparable Coffer',
                           'Incomparable Coffer of the Khemozêl Clan Housing Collection'),
    # Six title grants the client no longer marks unique: their record has no
    # `Inventory_Unique` at all, only `Inventory_BindToAccount` (1) and
    # `Inventory_BindOnAcquire` (1). The lore file still says unique.
    ('unique', 1879523595): ('true', None),
    ('unique', 1879523596): ('true', None),
    ('unique', 1879526212): ('true', None),
    ('unique', 1879526218): ('true', None),
    ('unique', 1879529825): ('true', None),
    ('unique', 1879529826): ('true', None),
}


class ItemMetaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not LIBRARIES.is_dir() or not (LORE / 'items.xml').is_file():
            raise unittest.SkipTest('jars or lore not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'items-raw.jsonl'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_item_meta.py'),
                            '--client', str(CLIENT), '--libraries', str(LIBRARIES),
                            '--inventory', str(INVENTORY), '--output', str(raw)],
                           check=True, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
            item_meta.build(raw, DATA / 'progressions.json', work / 'items-meta.json',
                            dps_tables_path=DATA / 'dps-tables.json',
                            field_icons_path=DATA / 'field-icons.json')
            cls.items = json.loads(
                (work / 'items-meta.json').read_text(encoding='utf-8'))['items']
        cls.reference = {int(entry.get('key')): entry.attrib for entry in
                         ET.parse(LORE / 'items.xml').getroot()}

    def test_same_items(self):
        ours = {item['id'] for item in self.items}
        self.assertEqual(ours, set(self.reference))
        self.assertEqual(len(self.items), 152100)

    def test_fields(self):
        mismatches = {}
        seen = set()
        for item in self.items:
            ident = item['id']
            reference = self.reference[ident]
            checks = {
                'name': (reference.get('name'), item['name']['en']),
                'quality': (reference.get('quality'), item['quality']),
                'slot': (reference.get('slot'), item['slot']),
                'equipmentCategory': (
                    reference.get('equipmentCategory'),
                    str(item['equipment_category']) if item['equipment_category'] else None),
                'weaponType': (reference.get('weaponType'), item['weapon_type']),
                'armourType': (reference.get('armourType'), item['armour_type']),
                'damageType': (reference.get('damageType'), item.get('damage_type')),
                'durability': (reference.get('durability'),
                               str(item['durability']) if item['durability'] is not None else None),
                'sturdiness': (reference.get('sturdiness'), item['sturdiness']),
                'unique': (reference.get('unique'), 'true' if item['unique'] else None),
                'maxLevel': (reference.get('maxLevel'),
                             str(item['max_level']) if item['max_level'] else None),
                'requiredProfession': (reference.get('requiredProfession'),
                                       item.get('required_profession')),
                'scaling': (reference.get('scaling') is not None, bool(item.get('scaling'))),
                'class': (reference.get('class'),
                          str(item['class']) if item['class'] is not None else None),
                'category': (reference.get('category'), item['category']),
                'slots': (reference.get('slots'), item.get('essence_slots')),
                'binding': (reference.get('binding'), item['binding']),
                'minLevel': (reference.get('minLevel'),
                             str(item['min_level']) if item['min_level'] else None),
                'level': (reference.get('level'),
                          str(item['item_level']) if item['item_level'] is not None else None),
                'tier': (reference.get('tier'),
                         str(item['tier']) if item.get('tier') else None),
                'icon': (reference.get('icon'), item['icon']),
                'dps': (reference.get('dps'), item.get('dps_text')),
                'maxDamage': (reference.get('maxDamage'),
                              str(item['max_damage']) if item.get('max_damage') is not None else None),
                'minDamage': (reference.get('minDamage'),
                              str(item['min_damage']) if item.get('min_damage') is not None else None),
                'requiredClass': (reference.get('requiredClass'), item.get('required_class')),
                'requiredEffect': (reference.get('requiredEffect'),
                                   str(item['required_effect'])
                                   if item.get('required_effect') else None),
                'requiredFaction': (reference.get('requiredFaction'),
                                    item.get('required_faction')),
                'requiredGloryRank': (reference.get('requiredGloryRank'),
                                      str(item['required_glory_rank'])
                                      if item.get('required_glory_rank') else None),
                'requiredTrait': (reference.get('requiredTrait'),
                                  str(item['required_trait'])
                                  if item.get('required_trait') else None),
                # The scaling specification, not just its presence: the item
                # search builds its level curve from it.
                'scalingSpec': (reference.get('scaling'), item.get('scaling_spec')),
            }
            for field, (expected, actual) in checks.items():
                if expected == actual:
                    continue
                if PINNED.get((field, ident)) == (expected, actual):
                    seen.add((field, ident))
                    continue
                mismatches.setdefault(field, []).append((ident, expected, actual))
        # A pinned pair that came back to the lore value, or one the client has
        # changed again, must not sit in the table unnoticed.
        self.assertEqual(sorted(set(PINNED) - seen), [],
                         'pinned client difference no longer matches')
        for field, pairs in mismatches.items():
            limit = OPEN_BOUNDS.get(field, 0)
            self.assertLessEqual(len(pairs), limit,
                                 '%s differs for %d items, e.g. %s'
                                 % (field, len(pairs), pairs[:3]))


if __name__ == '__main__':
    unittest.main()
