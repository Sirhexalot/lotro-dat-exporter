"""Untranslated client text falls back across languages instead of the record id.

The patch of 09.12.2026 ships the Yule festival before its translation: the
German slot carries the English text and the English and French slots are empty.
The catalogue must not show the record id as a name in those languages.
"""
import unittest

from llb.catalogue.build import pick_text


class PickTextTest(unittest.TestCase):
    def test_the_locale_wins_when_it_has_text(self):
        texts = {'de': 'Deutsch', 'en': 'English', 'fr': 'Français'}
        self.assertEqual(pick_text(texts, 'fr'), 'Français')

    def test_english_comes_before_german(self):
        self.assertEqual(pick_text({'en': 'English', 'de': 'Deutsch'}, 'fr'), 'English')

    def test_a_remaining_language_fills_the_gap(self):
        self.assertEqual(pick_text({'de': "You're Invited"}, 'en'), "You're Invited")
        self.assertEqual(pick_text({'fr': 'Français'}, 'de'), 'Français')

    def test_no_text_stays_empty(self):
        self.assertEqual(pick_text({}, 'en'), '')
        self.assertEqual(pick_text({'en': '', 'de': None}, 'en'), '')


if __name__ == '__main__':
    unittest.main()
