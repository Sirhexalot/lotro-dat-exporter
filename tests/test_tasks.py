"""Tasks: the quest records of a task board, read from the client export."""
import json
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import tasks as tasks_module

DATA = Path.home() / 'Developer/Lotro/lotro-data'
EXPORT = DATA / 'full-dat-en-de-fr-2026-12-08'
ITEMS = Path.home() / '.cache/llb-catalogue/items.json'
FACTIONS = Path.home() / '.cache/llb-catalogue/factions.json'


class TasksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (EXPORT / 'quests.json').is_file():
            raise unittest.SkipTest('client export not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            tasks_module.build(EXPORT, ITEMS, FACTIONS, work / 'tasks.json')
            payload = json.loads((work / 'tasks.json').read_text(encoding='utf-8'))
        cls.payload = payload
        cls.by_id = {task['id']: task for task in payload['tasks']}

    def test_the_known_task(self):
        # A task board task: 10 trophies for reputation, repeatable without limit.
        task = self.by_id['700243C5']
        self.assertEqual(task['name']['de'], 'Eglain-Auftrag: Derbe Felle')
        self.assertEqual(task['level'], 26)
        self.assertEqual(task['hand_in'][0]['id'], '7000DB1A')
        self.assertEqual(task['hand_in'][0]['name']['de'], 'Derbes Fell')
        self.assertEqual(task['hand_in'][0]['count'], 10)
        self.assertEqual(task['faction']['name']['de'], 'Die Eglain')
        self.assertEqual(task['faction']['tier'], 2)
        self.assertEqual(task['max_times'], -1)

    def test_every_task_has_a_name_in_three_languages(self):
        for task in self.payload['tasks']:
            for language in ('de', 'en', 'fr'):
                self.assertTrue(task['name'].get(language), (task['id'], language))

    def test_hand_in_items_are_named(self):
        for task in self.payload['tasks']:
            for item in task.get('hand_in') or []:
                self.assertGreater(item['count'], 0, task['id'])
                self.assertTrue(item.get('name'), (task['id'], item['id']))

    def test_tasks_keep_their_objectives(self):
        without = [task['id'] for task in self.payload['tasks']
                   if not task.get('objectives')]
        self.assertLess(len(without), 10, without[:5])

    def test_counts_match_the_list(self):
        counts = self.payload['counts']
        self.assertEqual(counts['tasks'], len(self.payload['tasks']))
        self.assertEqual(counts['with_item'],
                         sum(1 for task in self.payload['tasks'] if task.get('hand_in')))
        self.assertEqual(counts['with_faction'],
                         sum(1 for task in self.payload['tasks'] if task.get('faction')))


if __name__ == '__main__':
    unittest.main()
