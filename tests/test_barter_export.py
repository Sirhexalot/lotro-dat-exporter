"""The barter stock from the client export (`exporters/export_barter.py`)."""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import barter

HERE = Path(__file__).resolve().parents[1]

REQUIRES = {
    'faction': {'id': '7000A892', 'tier': 3},
    'min_level': 75,
    'events': [{'text': {'de': 'Verfügbar während des Festes.',
                         'en': 'Available during the festival.',
                         'fr': 'Disponible pendant le festival.'},
                'world_event': '7003A2AB', 'operator': 1, 'value': 75}],
}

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
        ], 'requires': REQUIRES},
        '70000011': {'name': {}, 'offers': []},
    },
}


def exporter():
    """The stage-1 module, loaded from its file like the other exporters."""
    sys.path.insert(0, str(HERE / 'exporters'))
    spec = importlib.util.spec_from_file_location(
        'export_barter', HERE / 'exporters' / 'export_barter.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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

    def test_requires_reach_the_catalogue(self):
        data = self._build()
        self.assertEqual(data['profiles']['70000010']['requires'], REQUIRES)

    def test_price_names_are_written_in_id_order(self):
        """The price ids are a set; the file must not depend on their hash order."""
        items = {'items': {'70000020': {'name': {'de': 'A', 'en': 'A', 'fr': 'A'}},
                           '70000021': {'name': {'de': 'B', 'en': 'B', 'fr': 'B'}}}}
        with tempfile.TemporaryDirectory() as folder:
            raw = Path(folder) / 'barter-raw.json'
            raw.write_text(json.dumps(RAW), encoding='utf-8')
            item_file = Path(folder) / 'items.json'
            item_file.write_text(json.dumps(items), encoding='utf-8')
            data = barter.build_from_export(raw, item_file)
        self.assertEqual(list(data['names']), sorted(data['names']))
        self.assertEqual(list(data['names']), ['70000020', '70000021'])

    def test_an_older_export_builds_unchanged(self):
        """A raw file without `requires` keeps its offers and gains no field."""
        old = json.loads(json.dumps(RAW))
        old['profiles']['70000010'].pop('requires')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'barter-raw.json'
            path.write_text(json.dumps(old), encoding='utf-8')
            data = barter.build_from_export(path)
        profile = data['profiles']['70000010']
        self.assertEqual(profile['requires'], {})
        self.assertEqual(profile['offers'], old['profiles']['70000010']['offers'])
        self.assertEqual(list(profile), ['name', 'offers', 'requires'])


class RequirementsTest(unittest.TestCase):
    """`requirements()` reads the profile's `DefaultPermissionBlobStruct`."""

    def test_faction_tier_level_and_event(self):
        properties = {'DefaultPermissionBlobStruct': {
            'Usage_RequiredFaction': {'Usage_RequiredFaction_DataID': 0x7000A892,
                                      'Usage_RequiredFaction_Tier': 3},
            'Usage_MinLevel': 75,
            'Usage_WorldEvent_AllConditionList': [{
                'WorldEvent_WorldEvent': 0x7003A2AB,
                'WorldEvent_Operator': 1,
                'WorldEvent_ConditionValue': 75,
                'WorldEvent_Condition_UsageString': {
                    'value': 'Available once the Level Cap reaches 75.',
                    'texts': {'de': 'Verfügbar, sobald die maximale Stufe 75 erreicht.',
                              'en': 'Available once the Level Cap reaches 75.',
                              'fr': 'Disponible lorsque le niveau maximal atteint 75.'}},
            }],
        }}
        result = exporter().requirements(properties)
        self.assertEqual(result['faction'], {'id': '7000A892', 'tier': 3})
        self.assertEqual(result['min_level'], 75)
        self.assertEqual(result['events'][0]['world_event'], '7003A2AB')
        self.assertEqual(result['events'][0]['value'], 75)
        self.assertEqual(result['events'][0]['text']['de'],
                         'Verfügbar, sobald die maximale Stufe 75 erreicht.')

    def test_nothing_is_invented_when_no_requirement_is_stated(self):
        result = exporter().requirements(
            {'DefaultPermissionBlobStruct': {'Usage_AllowedWhileMounted': 1}})
        self.assertEqual(result, {})
        self.assertEqual(exporter().requirements({}), {})


if __name__ == '__main__':
    unittest.main()
