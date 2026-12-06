"""The string layer: table parsing, format building and the `${…}` renderer.

These tests need no client. They cover the parts that decide whether a text comes
out as the client shows it: the variable hash, `#n:` references, options with
tags, and the fallback that keeps an unresolved format.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lotro_dat_exporter.dat.strings import (KnownVariables, StringTableEntry,
                                            build_format, extract_tags,
                                            hash_name, parse_options, render)


class HashTest(unittest.TestCase):
    def test_name_hash(self):
        # The ids the string tables actually carry for these names.
        self.assertEqual(hash_name('NUMBER'), 87692962)
        self.assertEqual(hash_name('TOTAL'), 5851228)

    def test_runtime_ids(self):
        known = KnownVariables.load()
        self.assertEqual(known.name(65808821), 'PLAYER')
        self.assertEqual(known.name(246996147), 'CLASS')
        self.assertEqual(known.name(87692962), 'NUMBER')
        self.assertIsNone(known.name(12345))


class FormatTest(unittest.TestCase):
    def setUp(self):
        self.known = KnownVariables.load()

    def test_parts_without_variable_markers(self):
        entry = StringTableEntry(['Defeated spiders (', '/', ')'], [87692962, 5851228])
        self.assertEqual(build_format(entry, self.known),
                         'Defeated spiders (${NUMBER}/${TOTAL})')

    def test_part_with_a_variable_marker(self):
        entry = StringTableEntry(['Hello #1:!'], [87692962])
        self.assertEqual(build_format(entry, self.known), 'Hello ${NUMBER}!')

    def test_index_zero_adds_nothing(self):
        entry = StringTableEntry(['#0:only'], [87692962])
        self.assertEqual(build_format(entry, self.known), 'only')

    def test_unknown_variable_keeps_its_number(self):
        entry = StringTableEntry(['Hi ', '!'], [12345])
        self.assertEqual(build_format(entry, self.known), 'Hi ${#12345}!')

    def test_options_are_written_back(self):
        entry = StringTableEntry(['You meet #1:{a[m]|b[f]}!'], [87692962])
        self.assertEqual(build_format(entry, self.known),
                         'You meet ${NUMBER:a[m]|b[f]}!')

    def test_empty_tag_list_is_written_back(self):
        # The client writes an empty tag list as "[]"; it is not the same as none.
        entry = StringTableEntry(['#1:{a[m]|b[]}'], [87692962])
        self.assertEqual(build_format(entry, self.known), '${NUMBER:a[m]|b[]}')


class RenderTest(unittest.TestCase):
    def test_fills_a_known_variable(self):
        self.assertEqual(render('Hello ${NAME}', {'NAME': 'Frodo'}), 'Hello Frodo')

    def test_unknown_variable_renders_its_name(self):
        self.assertEqual(render('Hello ${NAME}', {}), 'Hello NAME')

    def test_strips_a_tag_suffix(self):
        self.assertEqual(render('${NAME}', {'NAME': 'Bauer[f]'}), 'Bauer')

    def test_chooses_the_matching_option(self):
        self.assertEqual(render('${X:er[m]|sie[f]}', {'X': 'Bauer[f]'}), 'sie')
        self.assertEqual(render('${X:er[m]|sie[f]}', {'X': 'Bauer[m]'}), 'er')

    def test_falls_back_to_the_option_without_tags(self):
        self.assertEqual(render('${X:one|two}', {'X': 'Bauer[m]'}), 'one')

    def test_extracts_tags(self):
        self.assertEqual(extract_tags('Bauer[f]'), 'f')
        self.assertIsNone(extract_tags('Bauer'))

    def test_parses_options_with_negative_tags(self):
        options = parse_options('a[m]|b[!f]')
        self.assertEqual(options[0].text, 'a')
        self.assertEqual([tag.code for tag in options[0].tags], ['m'])
        self.assertTrue(options[1].tags[0].negative)


if __name__ == '__main__':
    unittest.main()
