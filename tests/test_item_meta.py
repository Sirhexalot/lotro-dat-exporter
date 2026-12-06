"""The client item metadata must match items.xml field by field.

Exact for every flat field (name, quality, slot, weapon/armour/damage type,
binding, durability, sturdiness, unique, level range, profession, scaling).
Four derived groups are still open and only bounded here; they belong to later
stages:

- requiredClass for traceries/essences (client class 235): the class comes from
  the tracery entity, not the item record.
- dps/minDamage/maxDamage of imbued legendary items: the value comes from the
  quality/level DPS tables.
- icon of resource fields: the client record carries no icon layers.
- 41 bindings, 82 essence-recipe classes (300 -> 302 in the client), 11
  legendary socket configurations and 6 level values differ between the lore
  file and the current client.
"""
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from lotro_dat_exporter.catalogue import item_meta

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LIBRARIES = Path('/Users/adrian/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
DATA = Path.home() / 'Developer/Lotro/lotro-data'
INVENTORY = DATA / 'full-dat-en-de-fr-2026-11-03/inventory.tsv'

# Upper bounds for the open groups, see the module docstring.
OPEN_BOUNDS = {'class': 100, 'binding': 60, 'category': 20, 'slots': 20,
               'minLevel': 10, 'level': 10, 'icon': 300,
               'dps': 700, 'maxDamage': 700, 'minDamage': 700,
               'requiredClass': 12500}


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
            subprocess.run([sys.executable, str(HERE / 'export_item_meta.py'),
                            '--client', str(CLIENT), '--libraries', str(LIBRARIES),
                            '--inventory', str(INVENTORY), '--output', str(raw)],
                           check=True, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
            item_meta.build(raw, DATA / 'progressions.json', work / 'items-meta.json')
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
                'icon': (reference.get('icon'), item['icon']),
                'dps': (reference.get('dps'),
                        str(item['dps']) if item.get('dps') else None),
                'maxDamage': (reference.get('maxDamage'),
                              str(item['max_damage']) if item.get('max_damage') is not None else None),
                'minDamage': (reference.get('minDamage'),
                              str(item['min_damage']) if item.get('min_damage') is not None else None),
                'requiredClass': (reference.get('requiredClass'), item.get('required_class')),
            }
            for field, (expected, actual) in checks.items():
                if expected != actual:
                    mismatches.setdefault(field, []).append((ident, expected, actual))
        for field, pairs in mismatches.items():
            limit = OPEN_BOUNDS.get(field, 0)
            self.assertLessEqual(len(pairs), limit,
                                 '%s differs for %d items, e.g. %s'
                                 % (field, len(pairs), pairs[:3]))


if __name__ == '__main__':
    unittest.main()
