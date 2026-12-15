import unittest

from llb.catalogue.build import quest_flags
from llb.catalogue.format import entry_to_json, entry_to_lua


class QuestFlagTest(unittest.TestCase):
    def test_client_defaults_and_explicit_flags(self):
        self.assertEqual(quest_flags({}), {'shareable': True})
        self.assertEqual(quest_flags({'Quest_IsShareable': 0}), {'shareable': False})
        self.assertEqual(quest_flags({'Quest_IsShareable': 1, 'Quest_IsRaidQuest': 1}),
                         {'shareable': True, 'raid': True})

    def test_further_client_quest_flags_are_kept(self):
        flags = quest_flags({'Quest_IsShareable': 1,
                             'Quest_ContainsInstanceQuest': 1,
                             'Quest_CanBestowInsideInstance': 1,
                             'Quest_ShowRaidInJournal': 1,
                             'Quest_AutoShare': 1,
                             'Quest_PayToRepeatNow_Cost': 150})
        self.assertEqual(flags['contains_instance_quest'], True)
        self.assertEqual(flags['can_bestow_inside_instance'], True)
        self.assertEqual(flags['show_raid_in_journal'], True)
        self.assertEqual(flags['auto_share'], True)
        self.assertEqual(flags['pay_to_repeat_cost'], 150)
        # No currency unit is inferred from the plain Int client property.
        self.assertEqual({key for key in flags if 'cost' in key or 'currency' in key},
                         {'pay_to_repeat_cost'})
        json_entry = entry_to_json({'id': '00000001', 'name': 'Example', 'l': 1,
                                    'p': [], **flags}, 'quests')
        self.assertIs(json_entry['contains_instance_quest'], True)
        self.assertEqual(json_entry['pay_to_repeat_cost'], 150)
        self.assertNotIn('contains_instance_quest',
                         entry_to_lua(json_entry, 'quests'))

    def test_pay_to_repeat_cost_is_numeric_and_omits_zero_or_negative(self):
        # The client states 1,052 values: 1,014 positive, 19 -1 and 19 0.
        # Only the positive numeric cost is published; no currency is added.
        self.assertNotIn('pay_to_repeat_cost',
                         quest_flags({'Quest_PayToRepeatNow_Cost': 0}))
        self.assertNotIn('pay_to_repeat_cost',
                         quest_flags({'Quest_PayToRepeatNow_Cost': -1}))
        flags = quest_flags({'Quest_PayToRepeatNow_Cost': 5})
        self.assertEqual(flags['pay_to_repeat_cost'], 5)
        self.assertEqual(len([key for key in flags if key != 'shareable']), 1)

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
