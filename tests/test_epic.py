"""Epic story chain model: stations, variants, honest implications, Feldobar."""
import json
import os
import unittest
from collections import defaultdict
from pathlib import Path

from llb.catalogue import epic, format as fmt

BUILD = Path(os.environ.get('MQL_EPIC_CATALOGUE',
                            Path.home() / '.cache/llb-dist/epic-2026-12-15'))
CATALOGUE = BUILD / 'catalogue.json'
FELDOBAR = Path('/Users/adrian/Documents/07_Hobbys/Lotro/Companion-Test/exporter/'
                'output-2026-11-01/Feldobar-Quests-de.json')

ENUMS = {'QuestCategory': {
    '1': {'en': 'Epic - Vol. III, Book 1: Test Book'},
    '2': {'en': 'Before the Shadow, Prologue'},
    '3': {'en': 'Before the Shadow, Book 1'},
    '4': {'en': 'Before the Shadow, Afterword'},
    '5': {'en': 'Epic - Vol. I, Prologue'},
    '6': {'en': 'The Black Book of Mordor'},
    '7': {'en': 'Epic - Vol. I, Book 3: Test Branch'},
}}


def make_quest(ident, title, category, next_id=None, requires=(), either=(),
               instance=False, contains_instance=False, max_times=None):
    props = {'Quest_Category': int(category),
             'Quest_IsInstanceQuest': 1 if instance else 0}
    if next_id is not None:
        props['Quest_NextQuest'] = int(next_id, 16)
    if contains_instance:
        props['Quest_ContainsInstanceQuest'] = 1
    if max_times is not None:
        props['Quest_MaxTimesCompletable'] = max_times
    blob = {}
    if requires:
        blob['Usage_QuestRequirements'] = [
            {'Usage_Operator': operator, 'Usage_QuestID': int(target, 16),
             'Usage_QuestStatus': status}
            for operator, target, status in requires]
    if either:
        blob['Usage_QuestRequirements_OrList'] = [
            {'Usage_Operator': operator, 'Usage_QuestID': int(target, 16),
             'Usage_QuestStatus': status}
            for operator, target, status in either]
    props['DefaultPermissionBlobStruct'] = blob
    return {'id': ident, 'title': {'texts': {'en': title}}, 'properties': props}


def done(target):
    return (3, target, 0x30000000)


def underway(target, operator=3, status=0x10000000):
    return (operator, target, status)


def excluded(target):
    return (2, target, 0x30000000)


def fulfilled_stations(epic_entries, direct):
    """Stations completed by direct raw progress or by a chain implication.

    A completed member fulfils its station (one variant is enough); the
    published ``implies`` list then fulfils every earlier station.  The helper
    never marks another variant of the same station as individually completed:
    raw progress stays untouched and the caller marks the station.
    """
    station_members = defaultdict(set)
    member_station = {}
    for ident, fields in epic_entries.items():
        if 'station' in fields:
            station_members[fields['station']].add(ident)
            member_station[ident] = fields['station']
    stations = {member_station[i] for i in direct if i in member_station}
    changed = True
    while changed:
        changed = False
        for sid in list(stations):
            member = next(iter(station_members[sid]))
            for implied in epic_entries[member].get('implies', []):
                if implied not in stations:
                    stations.add(implied)
                    changed = True
    return stations


def station_members(epic_entries, station):
    return sorted(ident for ident, fields in epic_entries.items()
                  if fields.get('station') == station)


class EpicModelUnitTest(unittest.TestCase):
    def test_linear_chain_groups_variants_and_implies_transitively(self):
        quests = [
            make_quest('00000001', 'Foreword: Arrival', '1', next_id='00000002'),
            make_quest('00000002', 'Book 1, Chapter 1: Start', '1',
                       next_id='00000003', requires=[done('00000001')]),
            make_quest('00000003', 'Chapter 2: Variant A', '1',
                       next_id='00000004', requires=[done('00000002')]),
            make_quest('00000004', 'Chapter 2: Variant B', '1',
                       next_id='00000005', requires=[done('00000002')]),
            make_quest('00000005', 'Chapter 3: Finish', '1',
                       either=[done('00000003'), done('00000004')]),
        ]
        result = epic.build_epic(quests, ENUMS)['quests']
        one, two, three, four, five = (result['%08X' % i] for i in range(1, 6))
        self.assertEqual(two['station'], 'epic:vol3:book-1:1')
        self.assertEqual(two['order'], 2)
        self.assertEqual(two['book_kind'], 'book')
        self.assertTrue(two['counts_progress'])
        self.assertEqual(three['station'], four['station'])
        self.assertEqual(three['variants'], ['00000004'])
        self.assertEqual(four['variants'], ['00000003'])
        self.assertEqual(five['order'], 4)
        self.assertEqual(five['implies'], [
            'epic:vol3:book-1:foreword', 'epic:vol3:book-1:1',
            'epic:vol3:book-1:2'])

    def test_optional_errand_with_chapter_title_is_side_not_a_station(self):
        quests = [
            make_quest('00000001', 'Book 1, Chapter 1: Main', '1',
                       next_id='00000003'),
            make_quest('00000002', 'Chapter 1: Side Errand', '1',
                       requires=[underway('00000001', 1)]),
            make_quest('00000003', 'Chapter 2: Next', '1',
                       requires=[done('00000001')]),
        ]
        result = epic.build_epic(quests, ENUMS)['quests']
        side = result['00000002']
        self.assertEqual(side['role'], 'side')
        self.assertEqual(side['side_kind'], 'optional')
        self.assertNotIn('station', side)
        self.assertFalse(side['counts_progress'])
        self.assertEqual(result['00000001']['station'], 'epic:vol3:book-1:1')
        self.assertEqual(result['00000003']['order'], 2)

    def test_instance_part_joins_unique_chapter_station(self):
        quests = [
            make_quest('00000001', 'Book 1, Chapter 1: Arrival', '1',
                       next_id='00000002'),
            make_quest('00000002', 'Chapter 2: Night Falls On Sarn Ford', '1',
                       next_id='00000004', contains_instance=True),
            make_quest('00000003', 'Instance: Night Falls On Sarn Ford', '1',
                       instance=True),
            make_quest('00000004', 'Chapter 3: After', '1',
                       requires=[done('00000002')]),
            make_quest('00000005', 'Chronicle: Night Falls On Sarn Ford', '1'),
            make_quest('00000006', 'Interlude: No Other Way', '1', instance=True),
            make_quest('00000007', 'Instance: Unknown Place', '1', instance=True),
        ]
        result = epic.build_epic(quests, ENUMS)['quests']
        chapter = result['00000002']
        instance = result['00000003']
        self.assertEqual(instance['role'], 'instance')
        self.assertEqual(instance['station'], chapter['station'])
        self.assertEqual(instance['variants'], ['00000002'])
        self.assertIn('00000003', chapter['variants'])
        self.assertEqual(result['00000005']['role'], 'side')
        self.assertEqual(result['00000005']['side_kind'], 'chronicle')
        self.assertEqual(result['00000006']['role'], 'side')
        self.assertEqual(result['00000006']['side_kind'], 'interlude')
        self.assertEqual(result['00000007']['role'], 'side')
        self.assertEqual(result['00000007']['side_kind'], 'instance')

    def test_before_the_shadow_start_prologue_chain_and_skip_intro(self):
        quests = [
            make_quest('00000001', 'Prologue, Chapter 1: One', '2'),
            make_quest('00000002', 'Prologue, Chapter 2: Two', '2',
                       next_id='00000003', requires=[done('00000001')]),
            make_quest('00000003', 'Prologue, Chapter 3: Three', '2',
                       next_id='00000004', requires=[done('00000002')]),
            make_quest('00000004', 'Book 1, Chapter 1: Start', '3',
                       requires=[done('00000003')]),
            make_quest('00000005', 'Skip Introduction', '2'),
            make_quest('00000006', 'A Larger World', '2'),
            make_quest('00000007', 'Instance: Humble Beginnings', '2',
                       instance=True),
            make_quest('00000008', 'Afterword: Later', '4'),
        ]
        result = epic.build_epic(quests, ENUMS)
        fields = result['quests']
        one, two, book1 = (fields[k] for k in ('00000001', '00000002', '00000004'))
        self.assertTrue(one['start'])
        self.assertEqual(one['chain'], 'epic:before-the-shadow')
        self.assertEqual(one['order'], 1)
        self.assertEqual(two['order'], 2)
        self.assertIn('epic:before-the-shadow:prologue:1', two['implies'])
        self.assertEqual(book1['order'], 4)
        self.assertIn('epic:before-the-shadow:prologue:3', book1['implies'])
        self.assertFalse(one['counts_progress'])
        self.assertFalse(two['counts_progress'])
        self.assertTrue(book1['counts_progress'])
        self.assertEqual(fields['00000005']['role'], 'side')
        self.assertEqual(fields['00000005']['side_kind'], 'skip_intro')
        self.assertEqual(fields['00000006']['side_kind'], 'intro')
        self.assertEqual(fields['00000007']['side_kind'], 'intro')
        self.assertFalse(fields['00000005']['counts_progress'])
        self.assertEqual(fields['00000008']['side_kind'], 'afterword')
        chain = result['chains'][0]
        self.assertEqual(chain['id'], 'epic:before-the-shadow')
        self.assertTrue(chain['start'])
        self.assertEqual(chain['books'][0]['kind'], 'prologue')

    def test_old_unnumbered_prologue_is_side_and_does_not_infer(self):
        quests = [
            make_quest('00000001', 'Prologue: One', '5', next_id='00000002'),
            make_quest('00000002', 'Prologue: Two', '5', requires=[done('00000001')]),
        ]
        result = epic.build_epic(quests, ENUMS)['quests']
        for ident in ('00000001', '00000002'):
            fields = result[ident]
            self.assertEqual(fields['role'], 'side')
            self.assertEqual(fields['side_kind'], 'prologue')
            self.assertFalse(fields['counts_progress'])
            self.assertNotIn('station', fields)
            self.assertNotIn('implies', fields)
            self.assertNotIn('start', fields)

    def test_repeatable_interlude_afterword_and_epilogue_are_side(self):
        quests = [
            make_quest('00000001', 'Book 1, Chapter 1: Main', '1'),
            make_quest('00000002', 'Chronicle: Story', '1'),
            make_quest('00000003', 'Interlude: Rest', '1'),
            make_quest('00000004', 'Replay: Main (Solo)', '1', max_times=-1),
            make_quest('00000005', 'Epilogue: End', '1'),
            make_quest('00000006', 'Chapter 2: Repeatable', '1', max_times=-1),
        ]
        fields = epic.build_epic(quests, ENUMS)['quests']
        self.assertEqual(fields['00000002']['side_kind'], 'chronicle')
        self.assertEqual(fields['00000003']['side_kind'], 'interlude')
        self.assertEqual(fields['00000004']['side_kind'], 'repeatable')
        self.assertEqual(fields['00000005']['side_kind'], 'epilogue')
        self.assertEqual(fields['00000006']['side_kind'], 'repeatable')
        self.assertEqual(fields['00000001']['role'], 'chapter')

    def test_variant_completion_fulfils_station_and_skips_side(self):
        quests = [
            make_quest('00000001', 'Book 1, Chapter 1: First', '1',
                       next_id='00000003'),
            make_quest('00000002', 'Chapter 2: Variant A', '1',
                       requires=[done('00000001')], next_id='00000004'),
            make_quest('00000003', 'Chapter 2: Variant B', '1',
                       requires=[done('00000001')], next_id='00000004'),
            make_quest('00000004', 'Chapter 3: Last', '1',
                       either=[done('00000002'), done('00000003')]),
            make_quest('00000005', 'Chapter 2: Optional Errand', '1',
                       requires=[underway('00000002', 1)]),
        ]
        fields = epic.build_epic(quests, ENUMS)['quests']
        stations = fulfilled_stations(fields, {'00000002'})
        self.assertEqual(stations, {
            'epic:vol3:book-1:1', 'epic:vol3:book-1:2'})
        self.assertNotIn('00000005', {
            i for i, f in fields.items() if 'station' in f})

    def test_unnumbered_mutually_exclusive_choice_becomes_station(self):
        quests = [
            make_quest('00000001', 'Book 1, Chapter 4: Before', '1',
                       next_id='00000002'),
            make_quest('00000002', 'Choice A', '1', next_id='00000004',
                       requires=[underway('00000001', 3, 0x10000004),
                                 excluded('00000003')]),
            make_quest('00000003', 'Choice B', '1', next_id='00000004',
                       requires=[underway('00000001', 3, 0x10000004),
                                 excluded('00000002')]),
            make_quest('00000004', 'Book 1, Chapter 5: After', '1',
                       either=[done('00000002'), done('00000003')]),
        ]
        result = epic.build_epic(quests, ENUMS)
        fields = result['quests']
        self.assertEqual(fields['00000002']['role'], 'chapter')
        self.assertEqual(fields['00000002']['station'],
                         fields['00000003']['station'])
        self.assertEqual(fields['00000002']['variants'], ['00000003'])
        self.assertEqual(fields['00000002']['order'], 2)
        self.assertEqual(fields['00000004']['order'], 3)
        self.assertIn(fields['00000002']['station'],
                      fields['00000004']['implies'])
        self.assertEqual(fields['00000002']['implies'], [
            'epic:vol3:book-1:4'])

    def test_parallel_branches_do_not_imply_siblings_and_off_spine_does_not(self):
        quests = [
            make_quest('00000001', 'Book 1, Chapter 1: One', '1', next_id='00000002'),
            make_quest('00000002', 'Book 1, Chapter 2: Two', '1',
                       requires=[done('00000001')], next_id='00000003'),
            make_quest('00000003', 'Book 1, Chapter 3: Three', '1',
                       requires=[done('00000002')], next_id='00000004'),
            make_quest('00000004', 'Book 1, Chapter 4: Four', '1',
                       requires=[done('00000003')], next_id='00000007'),
            make_quest('00000005', 'Book 1, Chapter 5: Five', '1',
                       requires=[done('00000003')], next_id='00000007'),
            make_quest('00000006', 'Book 1, Chapter 6: Six', '1',
                       requires=[done('00000003')], next_id='00000007'),
            make_quest('00000007', 'Book 1, Chapter 7: Seven', '1',
                       requires=[done('00000004'), done('00000005'),
                                 done('00000006')]),
        ]
        fields = epic.build_epic(quests, ENUMS)['quests']
        four, five, six, seven = (fields['%08X' % i] for i in range(4, 8))
        self.assertEqual(four['implies'], [
            'epic:vol3:book-1:1', 'epic:vol3:book-1:2', 'epic:vol3:book-1:3'])
        self.assertNotIn(five['station'], four['implies'])
        self.assertNotIn(four['station'], five['implies'])
        self.assertEqual(six['implies'], four['implies'])
        self.assertIn(four['station'], seven['implies'])
        self.assertIn(five['station'], seven['implies'])
        self.assertIn(six['station'], seven['implies'])

    def test_off_spine_numbered_branch_is_not_implied_by_later_chapter(self):
        quests = [
            make_quest('00000001', 'Chapter 3.1: Main', '6', next_id='00000004'),
            make_quest('00000002', 'Chapter 3.2: Offshoot A', '6',
                       requires=[underway('00000001', 3, 0x10000003)],
                       next_id='00000007'),
            make_quest('00000007', 'Chapter 3.2: Offshoot A2', '6',
                       requires=[done('00000002')]),
            make_quest('00000003', 'Chapter 3.3: Offshoot B', '6',
                       requires=[underway('00000001', 3, 0x10000003)],
                       next_id='00000008'),
            make_quest('00000008', 'Chapter 3.3: Offshoot B2', '6',
                       requires=[done('00000003')]),
            make_quest('00000004', 'Chapter 3.4: Main Again', '6',
                       requires=[done('00000001')], next_id='00000006'),
            make_quest('00000005', 'Chapter 3.5: Later', '6',
                       requires=[done('00000004')], next_id='00000006'),
        ]
        fields = epic.build_epic(quests, ENUMS)['quests']
        later = fields['00000005']
        self.assertNotIn('epic:black-book:book:3.2', later['implies'])
        self.assertNotIn('epic:black-book:book:3.3', later['implies'])
        self.assertIn('epic:black-book:book:3.1', later['implies'])
        self.assertIn('epic:black-book:book:3.1',
                      fields['00000002']['implies'])


class EpicCatalogueTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CATALOGUE.is_file():
            raise unittest.SkipTest('epic catalogue build not present: %s' % BUILD)
        cls.catalogue = json.loads(CATALOGUE.read_text(encoding='utf-8'))
        cls.quests = {row['id']: row for row in cls.catalogue['quests']['en']}
        cls.visible = {ident: row for ident, row in cls.quests.items()
                       if not row.get('hidden')}
        cls.fields = {ident: row['epic'] for ident, row in cls.visible.items()
                      if 'epic' in row}
        cls.stations = {row['id']: row for row in cls.catalogue['epic_stations']}

    def test_schema_chains_and_counts(self):
        self.assertEqual(self.catalogue['schema'], 3)
        chains = self.catalogue['epic_chains']
        self.assertEqual(len(chains), 10)
        self.assertEqual([chain['id'] for chain in chains], [
            'epic:vol1', 'epic:vol2', 'epic:vol3', 'epic:vol4', 'epic:vol5',
            'epic:before-the-shadow', 'epic:black-book',
            'epic:legacy-of-durin', 'epic:song-of-waves-and-wind',
            'epic:verses-of-victory'])
        self.assertEqual([chain['start'] for chain in chains],
                         [False] * 5 + [True] + [False] * 4)
        self.assertEqual(len(self.fields), 1551)
        roles = defaultdict(int)
        side = defaultdict(int)
        for fields in self.fields.values():
            roles[fields['role']] += 1
            if fields['role'] == 'side':
                side[fields['side_kind']] += 1
        self.assertEqual(dict(roles), {'chapter': 971, 'instance': 224, 'side': 356})
        self.assertEqual(side['optional'], 33)
        self.assertEqual(side['prologue'], 62)
        self.assertEqual(side['skip_intro'], 2)
        self.assertEqual(side['placeholder'], 0)
        self.assertEqual(side['repeatable'], 8)
        hidden_epic = [row['epic'] for row in self.quests.values()
                       if row.get('hidden') and 'epic' in row]
        self.assertEqual(len(hidden_epic), 3)
        self.assertTrue(all(row['side_kind'] == 'placeholder'
                            for row in hidden_epic))
        stations = {fields['station'] for fields in self.fields.values()
                    if 'station' in fields}
        self.assertEqual(len(stations), 908)
        self.assertEqual(len(self.stations), 908)

    def test_before_the_shadow_anchor_quests(self):
        fields = self.fields
        self.assertEqual(fields['70061B9B']['station'],
                         'epic:before-the-shadow:prologue:1')
        self.assertEqual(fields['70061B9B']['order'], 1)
        self.assertFalse(fields['70061B9B']['counts_progress'])
        self.assertTrue(fields['70061B9B']['start'])
        self.assertEqual(fields['70061BAB']['station'],
                         fields['7006346D']['station'])
        self.assertEqual(len(fields['70061BAB']['variants']), 12)
        self.assertIn('7006346D', fields['70061BAB']['variants'])
        self.assertEqual(fields['70061BC9']['station'],
                         'epic:before-the-shadow:book-1:1')
        self.assertEqual(fields['70061BC9']['order'], 7)
        self.assertEqual(fields['70061BC9']['implies'], [
            'epic:before-the-shadow:prologue:%d' % i for i in range(1, 7)])
        self.assertTrue(fields['70061BC9']['counts_progress'])
        self.assertEqual(fields['70061B9A']['side_kind'], 'intro')
        self.assertEqual(fields['7006685B']['side_kind'], 'skip_intro')
        self.assertEqual(fields['70066D5C']['side_kind'], 'skip_intro')
        self.assertNotIn('station', fields['7006685B'])
        self.assertEqual(fields['70061CA8']['side_kind'], 'afterword')
        self.assertEqual(fields['70061CA3']['order'], 37)

    def test_side_content_and_instance_anchors(self):
        fields = self.fields
        self.assertEqual(fields['70009EBC']['role'], 'side')
        self.assertEqual(fields['70009EBC']['side_kind'], 'optional')
        self.assertEqual(fields['700001C2']['role'], 'chapter')
        self.assertEqual(fields['700001C2']['chapter'], 'foreword')
        self.assertEqual(fields['700479F5']['side_kind'], 'interlude')
        self.assertEqual(fields['70048CDC']['side_kind'], 'interlude')
        self.assertEqual(fields['700266E1']['side_kind'], 'repeatable')
        self.assertEqual(fields['70052359']['side_kind'], 'repeatable')
        self.assertEqual(fields['70021D1B']['side_kind'], 'chronicle')
        self.assertEqual(fields['70010047']['role'], 'instance')
        self.assertEqual(fields['70010047']['station'],
                         fields['70010175']['station'])
        self.assertEqual(fields['70000148']['side_kind'], 'prologue')
        self.assertEqual(fields['7000F9DC']['side_kind'], 'prologue')
        self.assertEqual(fields['7002093B']['role'], 'chapter')
        self.assertFalse(fields['7002093B']['counts_progress'])

    def test_alternative_choice_and_parallel_branches_in_catalogue(self):
        fields = self.fields
        # Vol. III Book 1: Halros choice between chapters 4 and 5.
        go, stay = fields['70020997'], fields['70020998']
        self.assertEqual(go['station'], stay['station'])
        self.assertEqual(go['variants'], ['70020998'])
        self.assertEqual(go['order'], 6)
        self.assertEqual(fields['70020999']['order'], 7)
        self.assertIn(go['station'], fields['70020999']['implies'])
        self.assertEqual([self.stations[s]['order'] for s in
                          fields['70020999']['implies']], [1, 2, 3, 4, 5, 6])
        # Vol. I Book 3: chapters 4, 5 and 6 are parallel branches.
        branch4 = set(fields['700000FF']['implies'])
        branch5 = set(fields['700000F7']['implies'])
        branch6 = set(fields['70000102']['implies'])
        self.assertEqual(branch4, branch5)
        self.assertEqual(branch5, branch6)
        self.assertEqual(fields['700000FF']['station'], 'epic:vol1:book-3:4')
        self.assertEqual(fields['700000F7']['station'], 'epic:vol1:book-3:5')
        self.assertEqual(fields['70000102']['station'], 'epic:vol1:book-3:6')
        self.assertNotIn('epic:vol1:book-3:4', branch5)
        self.assertNotIn('epic:vol1:book-3:4', branch6)
        self.assertNotIn('epic:vol1:book-3:5', branch6)
        merged = fields['70000103']['implies']
        self.assertIn('epic:vol1:book-3:4', merged)
        self.assertIn('epic:vol1:book-3:5', merged)
        self.assertIn('epic:vol1:book-3:6', merged)
        # Black Book chapters 3.2/3.3 are off-spine and never silently implied.
        later = fields['70048C59']['implies']
        self.assertNotIn('epic:black-book:book:3.2', later)
        self.assertNotIn('epic:black-book:book:3.3', later)
        self.assertIn('epic:black-book:book:3.1', later)

    def test_fields_identical_in_all_locales_and_in_lua(self):
        for locale in fmt.LOCALES:
            entries = {row['id']: row for row in self.catalogue['quests'][locale]
                       if not row.get('hidden')}
            for ident, fields in self.fields.items():
                self.assertEqual(entries[ident].get('epic'), fields,
                                 (locale, ident))
        sample = self.quests['70061BAB']
        record = fmt.entry_to_lua(sample, 'quests')
        self.assertIn('ep', record)
        self.assertEqual(record['ep'], fmt.epic_to_lua(sample['epic']))
        self.assertEqual(record['ep']['r'], 'chapter')
        self.assertFalse(record['ep']['cp'])
        self.assertTrue(record['ep']['st'])
        self.assertNotIn('ep', fmt.entry_to_lua({
            'id': '00000000', 'name': 'No epic', 'level': 1, 'path': []},
            'quests'))

    def test_chain_invariants_everywhere(self):
        stations = defaultdict(set)
        meta = {}
        for ident, fields in self.fields.items():
            if fields['role'] == 'side':
                self.assertFalse(fields['counts_progress'])
                self.assertNotIn('station', fields)
                self.assertNotIn('implies', fields)
                self.assertNotIn('variants', fields)
                continue
            stations[fields['station']].add(ident)
            meta[fields['station']] = (
                fields['chain'], fields['order'], fields.get('implies', []))
        for ident, fields in self.fields.items():
            if fields['role'] == 'side':
                continue
            members = stations[fields['station']]
            expected = sorted(members - {ident})
            self.assertEqual(fields.get('variants', []), expected)
            implied = fields.get('implies', [])
            if fields['order'] == 1:
                self.assertEqual(implied, [])
            else:
                self.assertTrue(implied)
                self.assertTrue(set(implied).issubset({
                    s for s in stations
                    if meta[s][0] == fields['chain']
                    and meta[s][1] < fields['order']}))
                for earlier in implied:
                    self.assertTrue(set(meta[earlier][2]).issubset(set(implied)))
            if fields['book_kind'] == 'prologue':
                self.assertFalse(fields['counts_progress'])
            else:
                self.assertTrue(fields['counts_progress'])
        # Station metadata in catalogue agrees with per-quest fields.
        for sid, info in self.stations.items():
            self.assertEqual(sorted(info['members']), sorted(stations[sid]))
            self.assertEqual(info['implies'], meta[sid][2])
            self.assertEqual(info['order'], meta[sid][1])
            self.assertEqual(info['chain'], meta[sid][0])

    def test_fieldobar_export_inference_and_before_the_shadow_case(self):
        if not FELDOBAR.is_file():
            self.skipTest('Feldobar export not present')
        data = json.loads(FELDOBAR.read_text(encoding='utf-8'))
        completed = {row['id_hex'] for row in data['quests']
                     if row['status'] == 'COMPLETED'}
        current = {row['id_hex'] for row in data['quests']
                   if row['status'] == 'CURRENT'}
        direct = completed & set(self.fields)
        self.assertEqual(len(direct), 762)
        stations = fulfilled_stations(self.fields, direct)
        self.assertEqual(len(stations), 512)
        direct_stations = {self.fields[i]['station'] for i in direct
                           if 'station' in self.fields[i]}
        newly = stations - direct_stations
        self.assertEqual(newly, {
            'epic:vol1:book-4:foreword',
            'epic:vol2:book-8:3', 'epic:vol2:book-8:4',
            'epic:vol2:book-8:5', 'epic:vol2:book-8:6'})
        # The exported field set yields the same 512 fulfilled stations as the
        # interrupted reference build; five of them are newly implied. Raw
        # progress has no Before the Shadow entry, so none is invented.
        self.assertFalse(any(self.stations[s]['chain'] == 'epic:before-the-shadow'
                             for s in stations))
        self.assertFalse(newly & {self.fields[i]['station'] for i in current
                                  if i in self.fields and 'station' in self.fields[i]})
        # A side errand never fulfils a station by itself; the Book 4 foreword
        # and the Book 8 instance/chapter chain are proven by implication.
        self.assertEqual(fulfilled_stations(self.fields, {'70009EBC'}), set())
        self.assertIn('epic:vol1:book-4:foreword', stations)

    def test_before_the_shadow_inference_cases(self):
        one = fulfilled_stations(self.fields, {'7006346D'})
        self.assertIn('epic:before-the-shadow:prologue:2', one)
        self.assertIn('epic:before-the-shadow:prologue:1', one)
        self.assertEqual({
            self.stations[s]['order'] for s in one}, {1, 2})
        # One completed class variant fulfils the whole chapter-2 station,
        # which holds 13 quests; the station is the unit, not 13 done quests.
        self.assertEqual(len(station_members(
            self.fields, 'epic:before-the-shadow:prologue:2')), 13)
        two = fulfilled_stations(self.fields, {'70061BC9'})
        self.assertEqual({self.stations[s]['order'] for s in two},
                         set(range(1, 8)))
        three = fulfilled_stations(self.fields, {'70061CA3'})
        self.assertEqual({self.stations[s]['order'] for s in three},
                         set(range(1, 38)))
        self.assertEqual(len(three), 37)
        self.assertNotIn('7006685B', three)
        self.assertNotIn('70061CA8', three)


if __name__ == '__main__':
    unittest.main()
