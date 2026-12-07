import unittest

from llb.catalogue.build import quest_flags
from llb.catalogue.format import entry_to_json, entry_to_lua


class QuestFlagTest(unittest.TestCase):
    def test_client_defaults_and_explicit_flags(self):
        self.assertEqual(quest_flags({}), {'shareable': True})
        self.assertEqual(quest_flags({'Quest_IsShareable': 0}), {'shareable': False})
        self.assertEqual(quest_flags({'Quest_IsShareable': 1, 'Quest_IsRaidQuest': 1}),
                         {'shareable': True, 'raid': True})

    def test_quest_flags_are_json_only_and_false_when_not_shareable(self):
        base = {'id': '00000001', 'name': 'Example', 'l': 1, 'p': []}
        shareable = entry_to_json({**base, 'shareable': True}, 'quests')
        raid = entry_to_json({**base, 'raid': True}, 'quests')
        not_shareable = entry_to_json({**base, 'shareable': False}, 'quests')
        deed = entry_to_json({**base, 'shareable': True, 'raid': True}, 'deeds')
        self.assertIs(shareable['shareable'], True)
        self.assertNotIn('raid', shareable)
        self.assertIs(not_shareable['shareable'], False)
        self.assertIs(raid['raid'], True)
        self.assertIs(raid['shareable'], False)
        self.assertNotIn('shareable', deed)
        self.assertNotIn('shareable', deed)
        self.assertNotIn('raid', deed)
        self.assertEqual(entry_to_lua(shareable, 'quests'),
                         entry_to_lua(entry_to_json(base, 'quests'), 'quests'))


if __name__ == '__main__':
    unittest.main()
