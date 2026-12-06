import json
import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'exporters'))

from export_sources import export, normalize


class ExportTests(unittest.TestCase):
    def test_classification(self):
        for props, expected in [({'Quest_Name': 'Q'}, 'quests'),
                                ({'Quest_Name': 'D', 'Quest_IsAccomplishment': 1}, 'deeds'),
                                ({'Area_Name': 'A'}, 'areas'), ({'Other': 4}, 'unclassified')]:
            self.assertEqual(normalize({'id': '70000001', 'properties': props})[0], expected)

    def test_nested_texts_and_errors(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            records = [{'id': '70000001', 'properties': {'Quest_Name': {'texts': {'de': 'Ä'}},
                        'Quest_ObjectiveArray': [{'line': {'texts': {'de': 'Ziel'}}}]}},
                       {'id': '70000002', 'error': 'missing'}]
            raw = root / 'input.jsonl'
            raw.write_text('\n'.join(json.dumps(r) for r in records), encoding='utf-8')
            report = export(raw, root)
            self.assertEqual(report['counts']['quests'], 1)
            self.assertEqual(report['errors'], 1)
            texts = json.loads((root / 'texts_de.json').read_text())
            self.assertEqual(texts[1]['property_path'], ['Quest_ObjectiveArray', 0, 'line'])
            self.assertEqual(texts[0]['text'], 'Ä')

    def test_duplicate_backend_ids_fail(self):
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d) / 'input.jsonl'
            row = json.dumps({'id': '70000001', 'properties': {}})
            raw.write_text(row + '\n' + row)
            with self.assertRaises(ValueError):
                export(raw, Path(d))

    def test_locations_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            point = {'id': '70000001', 'objective_index': 1, 'condition_index': 0,
                     'position': {'longitude': -75.1, 'latitude': -34.2, 'region': 1}}
            raw = root / 'input.jsonl'
            raw.write_text(json.dumps({'id': '70019558', 'properties':
                           {'QuestEventTargetLocations': [point]}}))
            self.assertEqual(export(raw, root)['locations'], 1)
            self.assertEqual(json.loads((root / 'locations.json').read_text()), [point])


if __name__ == '__main__':
    unittest.main()
