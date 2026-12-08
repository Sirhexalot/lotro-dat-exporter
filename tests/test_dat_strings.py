"""The string layer: table parsing, format building and the `${…}` renderer.

These tests need no client. They cover the parts that decide whether a text comes
out as the client shows it: the variable hash, `#n:` references, options with
tags, and the fallback that keeps an unresolved format.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from llb.dat.strings import (is_string_table, load_string_table, KnownVariables,
                            StringTableEntry, build_format, extract_tags,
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

class StringTableDiagnosticsTest(unittest.TestCase):
    """A failed table names the entry, the offset and the bytes it saw."""

    def test_non_table_reports_entry_and_first_bytes(self):
        roh = bytes.fromhex('39000000') + bytes.fromhex('0A000000') + b'\x00' * 8
        with self.assertRaises(ValueError) as fehler:
            load_string_table(roh, '0x0A000754')
        text = str(fehler.exception)
        self.assertIn('in 0x0A000754', text)
        self.assertIn('first bytes 39 00 00 00 0A 00 00 00', text)

    def test_wrong_entry_marker_names_token_and_offset(self):
        # table id, marker 0, one entry: token, marker 1 instead of 0
        roh = (bytes.fromhex('6A530125') + bytes.fromhex('00000000')
               + bytes([1, 3]) + bytes.fromhex('00000000') + bytes.fromhex('01000000'))
        with self.assertRaises(ValueError) as fehler:
            load_string_table(roh)
        text = str(fehler.exception)
        self.assertIn('marker 1 at offset 10', text)

    def test_short_record_is_named(self):
        with self.assertRaises(ValueError) as fehler:
            load_string_table(b'\x01\x02')
        self.assertIn('only 2 bytes', str(fehler.exception))

    def test_only_the_25_range_counts_as_table(self):
        self.assertTrue(is_string_table(0x2501536A))
        self.assertFalse(is_string_table(0x0A000754))
        self.assertFalse(is_string_table(0xFF000000))

