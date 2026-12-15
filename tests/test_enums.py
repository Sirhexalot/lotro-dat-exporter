"""The enum labels must come from the client, byte-identical to the data copy."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LIBRARIES = Path('/Users/adrian/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib')
REFERENCE = Path.home() / 'Developer/Lotro/lotro-data/enums/enum-names.json'


class EnumExportTest(unittest.TestCase):
    def test_reproduces_the_reference(self):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            self.skipTest('LOTRO client not installed')
        if not LIBRARIES.is_dir() or not REFERENCE.is_file():
            self.skipTest('delta jars or reference not present')
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'enum-names.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_enums.py'),
                            '--client', str(CLIENT), '--libraries', str(LIBRARIES),
                            '--output', str(target)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.assertEqual(target.read_bytes(), REFERENCE.read_bytes(),
                             'enum labels differ from the client export')
        data = json.loads(REFERENCE.read_text(encoding='utf-8'))
        # Every table `export_enums.py` reads, by the client data id it reads:
        # 587202659 CraftTier (18 entries), 587202661 CraftingUICategory (517),
        # 587203638 AllegianceGroup (4: Mordor, Gundabad, Umbar), 587203159
        # HouseType (41: Standard/Deluxe/Kinship House) were added with the
        # recipes, allegiances and housing stages; 587202671 MapNoteDiscoverable
        # (2,657 literal Discoverable_lm_* keys) and 587203737 HobbyBirdType
        # (475 literal bird type labels) were added for landmarks and birds and
        # are read from the client like the others.
        self.assertEqual(set(data), {'QuestCategory', 'AccomplishmentUITab', 'MapNoteType',
                                     'TraitTreeType', 'TraitTreeBranchType', 'TraitGroup',
                                     'TraitTreeCell', 'ItemQuality', 'DamageType',
                                     'ItemSturdiness', 'CraftTier', 'CraftingUICategory',
                                     'ItemClass', 'EquipmentCategory',
                                     'CharacterClass', 'SkillCategory', 'Genus', 'Species',
                                     'SubSpecies', 'Alignment', 'ClassificationFilter',
                                     'TitleCategory', 'TitleExclusionGroup',
                                     'AllegianceGroup', 'HouseType',
                                     'MapNoteDiscoverable', 'HobbyBirdType'})
        self.assertEqual(data['QuestCategory']['1']['de'], 'Epos - Band I, Buch 7: Die verborgene Hoffnung')


if __name__ == '__main__':
    unittest.main()
