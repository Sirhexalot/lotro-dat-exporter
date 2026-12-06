"""The Python property decoder must agree with the Java backend.

The recorded `raw.jsonl` is the reference. The string layer is not ported yet, so
the comparison replaces rendered string info by a marker and checks everything
else: property names, nesting, numbers, bit fields and positions.
"""
import importlib.util
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
ARCHIVE = CLIENT / 'client_gamelogic.dat'
RAW = (Path.home() / 'Developer/Lotro/lotro-data'
       / 'full-dat-en-de-fr-2026-11-03/raw.jsonl')

sys.path.insert(0, str(HERE))

from lotro_dat_exporter.dat import DatArchive
from lotro_dat_exporter.dat.javafmt import java_float32
from lotro_dat_exporter.dat.jsonout import record_text
from lotro_dat_exporter.dat.properties import (DBPROPERTIES_OFFSET,
                                               PROPERTY_REGISTRY_ID,
                                               Position, PropertyDecoder,
                                               load_registry)


def load_tool():
    spec = importlib.util.spec_from_file_location(
        'dat_properties', HERE / 'tools/dat_properties.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class JavaFormatTest(unittest.TestCase):
    def test_float32_text(self):
        cases = [
            (102.4, '102.4'),
            (7.72, '7.72'),
            (399.92, '399.92'),
            (-71.88799, '-71.88799'),
            (15.0, '15.0'),
            (0.0, '0.0'),
            (-0.0, '-0.0'),
            (1e7, '1.0E7'),
            (1e-4, '1.0E-4'),
        ]
        for value, expected in cases:
            narrowed = struct.unpack('<f', struct.pack('<f', value))[0]
            self.assertEqual(java_float32(narrowed), expected, value)


class DecodeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not ARCHIVE.is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        cls.archive = DatArchive(ARCHIVE).open()
        cls.registry = load_registry(cls.archive.read(PROPERTY_REGISTRY_ID))
        cls.decoder = PropertyDecoder(cls.registry)

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, 'archive', None) is not None:
            cls.archive.close()

    def decode(self, record_id):
        entry = self.archive.entry(record_id)
        head = self.archive.read_prefix(entry, 8)
        class_index = struct.unpack_from('<I', head, 4)[0]
        data = self.archive.read(record_id + DBPROPERTIES_OFFSET)
        return class_index, self.decoder.decode(data)

    def test_registry_is_complete(self):
        self.assertGreater(len(self.registry), 20000)
        names = {definition.name for definition in self.registry.definitions.values()}
        self.assertIn('Dungeon_Name', names)
        self.assertIn('Quest_ObjectiveArray', names)

    def test_reads_an_area(self):
        class_index, properties = self.decode(0x70000001)
        self.assertEqual(class_index, 691)
        self.assertEqual(len(properties), 10)
        self.assertEqual(properties.get('Area_AggroPing_BelowAllowedLevel_Radius').value, 15.0)
        self.assertEqual(properties.get('Dungeon_MapData').value, 2013265975)
        self.assertIn('Dungeon_Name', properties)

    def test_keeps_a_negative_int(self):
        class_index, properties = self.decode(0x7000009A)
        self.assertEqual(class_index, 1398)
        self.assertEqual(properties.get('Quest_MaxTimesCompletable').value, -1)

    def test_position_text(self):
        position = Position(region=1, instance=0, cell=0, block_x=93, block_y=122,
                            x=102.4, y=7.72, z=399.92)
        from lotro_dat_exporter.dat.jsonout import position_text
        self.assertEqual(
            position_text(position),
            'R=1,I=0,C=0,bx=93,by=122,x=102.4,y=7.72,z=399.92 '
            '=> Lon=-71.88799/lat=-26.761396')

    def test_structure_matches_the_java_export(self):
        if not RAW.is_file():
            self.skipTest('recorded export not present')
        tool = load_tool()
        checked = 0
        with RAW.open(encoding='utf-8') as source:
            for line in source:
                line = line.rstrip('\n')
                record_id = int(line.split('"id":"', 1)[1][:8], 16)
                entry = self.archive.entry(record_id)
                if entry is None:
                    continue
                head = self.archive.read_prefix(entry, 8)
                if len(head) < 8:
                    continue
                class_index = struct.unpack_from('<I', head, 4)[0]
                data = self.archive.read(record_id + DBPROPERTIES_OFFSET)
                if data is None:
                    continue
                text = record_text(record_id, class_index, self.decoder.decode(data))
                self.assertTrue(tool.same_structure(line, text),
                                '%08X differs from the Java export' % record_id)
                checked += 1
                if checked >= 200:
                    break
        self.assertEqual(checked, 200)

    def test_matches_a_fresh_java_run(self):
        """Byte for byte, texts included, against the Java backend itself."""
        libraries = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/lib'
        if not libraries.is_dir():
            self.skipTest('decoder jars not installed')
        jars = [next(libraries.glob(stem + '-[0-9]*.jar'), None) for stem in
                ('delta-lotro-dat-utils', 'delta-common', 'delta-json', 'slf4j-api')]
        if None in jars:
            self.skipTest('decoder jars not installed')

        from lotro_dat_exporter.dat.strings import (KnownVariables, StringsManager,
                                                    TextContext)
        known = KnownVariables.load()
        managers = {}
        for locale, name in (('en', 'client_local_English.dat'),
                             ('de', 'client_local_DE.dat'),
                             ('fr', 'client_local_FR.dat')):
            path = CLIENT / name
            if path.is_file():
                managers[locale] = StringsManager(DatArchive(path).open(), known)
        if len(managers) != 3:
            self.skipTest('client locale archives not installed')
        context = TextContext(managers, known, 'en')

        ids = ['70000001', '70000003', '70000007', '7000000A', '70000057',
               '70000101', '7001819C', '700715A5', '70075AAB', '70075DF1']
        try:
            with tempfile.TemporaryDirectory() as folder:
                work = Path(folder)
                classpath = ':'.join(str(jar) for jar in jars)
                subprocess.run(['javac', '--release', '8', '-cp', classpath,
                                '-d', str(work), str(HERE / 'DatSourceReader.java')],
                               check=True, capture_output=True)
                (work / 'ids.txt').write_text('\n'.join(ids), encoding='utf-8')
                output = subprocess.run(
                    ['java', '-cp', str(work) + ':' + classpath, 'DatSourceReader',
                     str(CLIENT), 'en,de,fr', str(work / 'ids.txt')],
                    check=True, capture_output=True, text=True).stdout
            reference = [line for line in output.splitlines() if line.strip()]
            self.assertEqual(len(reference), len(ids))
            for line in reference:
                record_id = int(line.split('"id":"', 1)[1][:8], 16)
                entry = self.archive.entry(record_id)
                head = self.archive.read_prefix(entry, 8)
                class_index = struct.unpack_from('<I', head, 4)[0]
                text = record_text(record_id, class_index,
                                   self.decoder.decode(
                                       self.archive.read(record_id + DBPROPERTIES_OFFSET)),
                                   context)
                self.assertEqual(text, line, '%08X differs' % record_id)
        finally:
            for manager in managers.values():
                manager.archive.close()


if __name__ == '__main__':
    unittest.main()
