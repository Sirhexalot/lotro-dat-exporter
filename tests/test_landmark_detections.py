"""Landmark detections reach the catalogue details."""
import json
import unittest
from pathlib import Path

DETAILS = Path.home() / '.cache/llb-catalogue/catalogue-details-de.json'


class LandmarkDetectionTest(unittest.TestCase):
    def test_known_quest_carries_its_detection(self):
        if not DETAILS.is_file():
            self.skipTest('catalogue details not built')
        entries = json.loads(DETAILS.read_text(encoding='utf-8'))['entries']
        steps = [step for step in entries['70000612']['steps']
                 if step.get('detections')]
        self.assertTrue(steps)
        landmark = steps[0]['detections'][0][1]
        # 1879049751 is the spring near Archet ("Find the spring").
        self.assertEqual(landmark, '%08X' % 1879049751)

    def test_detections_are_complete(self):
        if not DETAILS.is_file():
            self.skipTest('catalogue details not built')
        entries = json.loads(DETAILS.read_text(encoding='utf-8'))['entries']
        total = sum(len(step.get('detections') or [])
                    for entry in entries.values()
                    for step in entry.get('steps') or [])
        self.assertEqual(total, 2444)


if __name__ == '__main__':
    unittest.main()
