"""The WState decoder: class library, the geo record and the virtue map.

Both records are object graphs, not property sets. The tests check the shape and
the ordering the Java backend produced; the byte comparison against it lives in
the export itself (72 MB is too much for a unit test).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lotro_dat_exporter.dat import DatArchive
from lotro_dat_exporter.dat.backend import virtue_map
from lotro_dat_exporter.dat.geo import GEO_ATTRIBUTE, AchievableGeoData
from lotro_dat_exporter.dat.wstate import (CLASS_LIBRARY_ID, decode_wstate,
                                           load_classes_registry)

CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
ARCHIVE = CLIENT / 'client_gamelogic.dat'


class WStateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not ARCHIVE.is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        cls.archive = DatArchive(ARCHIVE).open()
        cls.registry = load_classes_registry(cls.archive.read(CLASS_LIBRARY_ID))

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, 'archive', None) is not None:
            cls.archive.close()

    def test_class_library(self):
        self.assertGreater(len(self.registry), 2000)
        definition = self.registry.get(2461)
        self.assertIsNotNone(definition)
        self.assertEqual(len(definition.attributes), 3)
        # The client writes attributes in declaration order and addresses them
        # by their sorted position; 265454674 is the geo data.
        self.assertEqual(definition.attributes[0].name, GEO_ATTRIBUTE)

    def test_geo_record(self):
        data_set = decode_wstate(self.archive.read(0x70019558), self.registry)
        instance = data_set.value_for_orphan()
        self.assertIsNotNone(instance)
        achievements = instance.get(GEO_ATTRIBUTE).achievements
        self.assertGreater(len(achievements), 10000)
        self.assertIsInstance(achievements[0], AchievableGeoData)
        self.assertIn(0x70000003, [item.achievable_id for item in achievements])
        # The client sorts by achievable id before writing; the smallest comes first.
        from lotro_dat_exporter.dat.geo import locations_json
        payload = locations_json(achievements)
        self.assertTrue(payload.startswith(
            '{"QuestEventTargetLocations":[{"id":"70000003","objective_index":1,'
            '"condition_index":0,"target_id":"70000002"'), payload[:160])

    def test_virtue_map(self):
        virtues = virtue_map(CLIENT)
        self.assertGreater(len(virtues), 1000)
        for property_id, trait_id in virtues.items():
            self.assertIsInstance(property_id, int)
            self.assertIsInstance(trait_id, int)


if __name__ == '__main__':
    unittest.main()
