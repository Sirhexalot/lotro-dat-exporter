"""The barter stock from the client export (`exporters/export_barter.py`)."""
import json
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import barter

RAW = {
    'vendors': {
        '70000001': {'name': {'de': 'Händler', 'en': 'Vendor', 'fr': 'Marchand'},
                     'title': {}, 'profiles': ['70000010']},
        '70000002': {'name': {'de': 'Test Bestower', 'en': 'Test Bestower', 'fr': ''},
                     'title': {}, 'profiles': ['70000011']},
    },
    'profiles': {
        '70000010': {'name': {'de': '', 'en': '', 'fr': ''}, 'offers': [
            {'give': [['70000020', 50], ['70000021', None, '70000030']],
             'receive': [['70000040', 1]]},
        ]},
        '70000011': {'name': {}, 'offers': []},
    },
}


class BarterExportTest(unittest.TestCase):
    def _build(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'barter-raw.json'
            path.write_text(json.dumps(RAW), encoding='utf-8')
            return barter.build_from_export(path)

    def test_curve_price_keeps_its_table(self):
        data = self._build()
        self.assertEqual(data['source'], 'client')
        give = data['profiles']['70000010']['offers'][0]['give']
        self.assertEqual(give[0], ['70000020', 50])
        self.assertEqual(give[1], ['70000021', None, '70000030'])

    def test_test_bestower_and_its_profile_are_dropped(self):
        data = self._build()
        self.assertNotIn('70000002', data['vendors'])
        self.assertEqual(list(data['profiles']), ['70000010'])


if __name__ == '__main__':
    unittest.main()
