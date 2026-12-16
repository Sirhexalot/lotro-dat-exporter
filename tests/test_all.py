"""The one-directory build: stage order and the manifest check."""
import json
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import all as build


def pfade(**ersatz) -> dict:
    """A resolved-input record without touching the real data folder."""
    base = {'data': Path('/daten'),
            'export': Path('/daten/full-dat-2026-01-02'),
            'npcs': Path('/daten/npcs-2026-01-02'),
            'positions': Path('/daten/did-positions-2026-01-02'),
            'placed': Path('/daten/placed-2026-01-02'),
            'rewards': Path('/daten/rewards-2026-01-02'),
            'recipes': Path('/daten/rezepte-2026-01-02'),
            'items': Path('/daten/items-2026-01-02'),
            'vendor_items': Path('/daten/vendor-items-2026-01-02'),
            'barters': Path('/daten/barter-raw.json'),
            'missions': Path('/daten/missions-raw.json'),
            'hobbies': Path('/daten/hobbies-raw.json'),
            'encounters': Path('/daten/encounters-raw.json'),
            'travel_raw': Path('/daten/travel-raw.json'),
            'inventory': Path('/daten/full-dat-2026-01-02/inventory.tsv')}
    base.update(ersatz)
    return base


class StageOrderTest(unittest.TestCase):
    def test_stages_are_unique_and_in_dependency_order(self):
        stages = list(build.STAGES)
        self.assertEqual(len(stages), len(set(stages)))
        for before, after in (('effects', 'skills'), ('skills', 'traits'),
                              ('skills', 'classes'), ('items', 'vendors'),
                              ('items', 'containers'), ('classes', 'containers'),
                              ('factions', 'travel'), ('mobs', 'catalogue'),
                              ('catalogue', 'mob-targets'), ('mob-targets', 'warbands'),
                              ('items', 'birds'), ('hobbies', 'birds'),
                              ('catalogue', 'birds'), ('catalogue', 'encounters')):
            self.assertLess(stages.index(before), stages.index(after),
                            '%s must run before %s' % (before, after))
        self.assertIn('water-areas', stages)

    def test_the_mob_table_exists_before_the_edge_projection(self):
        """A cold run must not write `targets` it cannot resolve.

        The catalogue stage projects the edges and checks every creature id
        against `mobs.json`; if that file is absent the projection is blind and
        writes dangling targets. Written out first, the mob stage makes the
        check work on a fresh directory. The projection itself is covered by
        `test_warband_edges.test_a_creature_is_reported_only_when_the_mob_table_exists`.
        """
        stages = list(build.STAGES)
        self.assertLess(stages.index('mobs'), stages.index('catalogue'))
        mobs_args = build.stage_args('mobs', Path('/out'), pfade())
        self.assertEqual(mobs_args[mobs_args.index('--output') + 1], '/out/mobs.json')

    def test_mob_targets_reads_the_edges_written_by_catalogue(self):
        args = build.stage_args('mob-targets', Path('/out'), pfade())
        self.assertEqual(args[args.index('--mobs') + 1], '/out/mobs.json')
        self.assertEqual(args[args.index('--edges') + 1], '/out/edges-en.json')
        self.assertEqual(args[args.index('--output') + 1], '/out/mobs.json')

    def test_vendors_receive_the_barter_export(self):
        """`--barter-export` is the file the reader actually uses.

        Without it `llb.catalogue.vendors` falls back to its own default
        (`~/.cache/llb-catalogue/barter-raw.json`), which is a build artefact of
        another run, not the resolved input.
        """
        args = build.stage_args('vendors', Path('/out'), pfade())
        self.assertIn('--barter-export', args)
        self.assertEqual(args[args.index('--barter-export') + 1],
                         '/daten/barter-raw.json')
        # The same file is no `barters.xml`; do not hand it to the XML fallback.
        self.assertNotIn('--barters', args)

    def test_item_stats_reads_its_own_export(self):
        """One export file in the data root; the module names the output file."""
        args = build.stage_args('item-stats', Path('/out'), pfade())
        self.assertEqual(args[args.index('--source') + 1], '/daten/item-stats.json')
        self.assertEqual(args[args.index('--output') + 1], '/out')

    def test_enriched_stages_receive_their_lookup_inputs(self):
        args = build.stage_args('mobs', Path('/out'), pfade())
        self.assertIn('--enums', args)
        self.assertEqual(args[args.index('--factions') + 1], '/out/factions.json')
        self.assertEqual(args[args.index('--geo-areas') + 1], '/daten/geo-areas.json')
        self.assertLess(build.STAGES.index('factions'), build.STAGES.index('mobs'))
        args = build.stage_args('items', Path('/out'), pfade())
        self.assertIn('--enums', args)
        args = build.stage_args('recipes', Path('/out'), pfade())
        self.assertEqual(args[args.index('--source') + 1],
                         '/daten/rezepte-2026-01-02/recipes.json')
        for stage in ('dungeons', 'housing', 'virtues'):
            args = build.stage_args(stage, Path('/out'), pfade())
            self.assertEqual(args[args.index('--traits') + 1], '/out/traits.json')

    def test_file_stages_write_a_json_path(self):
        output = Path('/tmp/x')
        for name in ('effects', 'skills', 'traits', 'classes', 'titles', 'factions',
                     'stats', 'mobs', 'disenchantments', 'item-sets', 'milestones',
                     'npcs', 'birds', 'encounters'):
            args = build.stage_args(name, output, pfade())
            self.assertIn('--output' if name not in ('traits',) else '--traits', args)
            target = args[args.index('--traits' if name == 'traits' else '--output') + 1]
            self.assertTrue(target.endswith('.json'), '%s: %s' % (name, target))

    def test_directory_stages_get_the_output_directory(self):
        output = Path('/tmp/x')
        for name in ('catalogue', 'items', 'item-stats', 'recipes', 'vendors',
                     'containers', 'instances', 'landmarks'):
            args = build.stage_args(name, output, pfade())
            self.assertIn('/tmp/x', ' '.join(args), name)
            self.assertNotIn('/tmp/x.json', ' '.join(args), name)

    def test_water_areas_stage_uses_reviewed_source_and_shard_path(self):
        args = build.stage_args('water-areas', Path('/out'),
                                pfade(water_areas=Path('/daten/water-areas-raw.json')))
        self.assertEqual(args, ['llb.catalogue.water_areas',
                                '--source', '/daten/water-areas-raw.json',
                                '--output', '/out/water-areas.json'])


class InputTest(unittest.TestCase):
    def test_newest_dated_directory_wins_per_family(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, datei in (('items-2026-01-02', 'items.json'),
                                ('items-2026-03-04', 'items.json'),
                                ('items-stats-2026-05-06', 'items.json'),
                                ('rewards-2026-01-02', 'rewards.json'),
                                ('rewards-stats-2026-05-06', 'rewards.json')):
                (root / name).mkdir()
                (root / name / datei).write_text('{}', encoding='utf-8')
            self.assertEqual(build.neueste(root, 'items-[0-9]*', 'items.json', 'items'),
                             root / 'items-2026-03-04')
            self.assertEqual(build.neueste(root, 'rewards-[0-9]*', 'rewards.json', 'rewards'),
                             root / 'rewards-2026-01-02')

    def test_a_family_without_any_directory_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(SystemExit) as fehler:
                build.neueste(Path(folder), 'rewards-[0-9]*', 'rewards.json', 'rewards')
        self.assertIn('rewards', str(fehler.exception))

    def test_resolved_inputs_reach_the_stages_that_pin_a_date(self):
        p = pfade()
        self.assertIn('/daten/items-2026-01-02/items.json',
                      ' '.join(build.stage_args('items', Path('/out'), p)))
        self.assertIn('/daten/barter-raw.json',
                      ' '.join(build.stage_args('vendors', Path('/out'), p)))
        self.assertIn('/daten/travel-raw.json',
                      ' '.join(build.stage_args('travel', Path('/out'), p)))
        milestones_args = ' '.join(build.stage_args('milestones', Path('/out'), p))
        self.assertIn('/daten/milestones-raw.json', milestones_args)
        self.assertIn('/daten/did-positions-2026-01-02/positions.jsonl', milestones_args)
        npc_args = ' '.join(build.stage_args('npcs', Path('/out'), p))
        self.assertIn('/daten/npcs-raw.json', npc_args)
        self.assertIn('/out/classes.json', npc_args)
        mission_args = ' '.join(build.stage_args('missions', Path('/out'), p))
        self.assertIn('/daten/missions-raw.json', mission_args)
        self.assertIn('/daten/full-dat-2026-01-02', mission_args)
        self.assertIn('/out/missions.json', mission_args)
        bird_args = ' '.join(build.stage_args('birds', Path('/out'), p))
        self.assertIn('/daten/hobbies-raw.json', bird_args)
        self.assertIn('/out/items.json', bird_args)
        self.assertIn('/out/hobbies.json', bird_args)
        self.assertIn('/out/catalogue.json', bird_args)
        self.assertIn('/daten/enums/enum-names.json', bird_args)
        self.assertIn('/out/birds.json', bird_args)
        encounter_args = ' '.join(build.stage_args('encounters', Path('/out'), p))
        self.assertIn('/daten/encounters-raw.json', encounter_args)
        self.assertIn('/out/catalogue.json', encounter_args)
        self.assertIn('/out/encounters.json', encounter_args)


class CheckTest(unittest.TestCase):
    def test_check_reports_a_changed_file_and_a_stray_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / 'a.json'
            data.write_text('{"kind": "a"}', encoding='utf-8')
            payload = build.manifest(root, ['a'])
            self.assertEqual(len(payload['files']), 1)
            self.assertEqual(build.check(root), 0)
            data.write_text('{"kind": "b"}', encoding='utf-8')
            self.assertEqual(build.check(root), 1)
            (root / 'stray.json').write_text('{}', encoding='utf-8')
            self.assertEqual(build.check(root), 1)
            data.write_text('{"kind": "a"}', encoding='utf-8')
            self.assertEqual(build.check(root), 1)  # the stray file still counts


if __name__ == '__main__':
    unittest.main()
