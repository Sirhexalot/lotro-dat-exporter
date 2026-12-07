"""The one-directory build: stage order and the manifest check."""
import json
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import all as build


class StageOrderTest(unittest.TestCase):
    def test_stages_are_unique_and_in_dependency_order(self):
        stages = list(build.STAGES)
        self.assertEqual(len(stages), len(set(stages)))
        for before, after in (('effects', 'skills'), ('skills', 'traits'),
                              ('skills', 'classes'), ('items', 'vendors'),
                              ('items', 'containers'), ('classes', 'containers'),
                              ('factions', 'travel')):
            self.assertLess(stages.index(before), stages.index(after),
                            '%s must run before %s' % (before, after))

    def test_file_stages_write_a_json_path(self):
        output = Path('/tmp/x')
        for name in ('effects', 'skills', 'traits', 'classes', 'titles', 'factions',
                     'stats', 'mobs', 'disenchantments', 'item-sets'):
            args = build.stage_args(name, output)
            self.assertIn('--output' if name not in ('traits',) else '--traits', args)
            target = args[args.index('--traits' if name == 'traits' else '--output') + 1]
            self.assertTrue(target.endswith('.json'), '%s: %s' % (name, target))

    def test_directory_stages_get_the_output_directory(self):
        output = Path('/tmp/x')
        for name in ('catalogue', 'items', 'recipes', 'vendors', 'containers',
                     'instances', 'landmarks'):
            args = build.stage_args(name, output)
            self.assertIn('/tmp/x', ' '.join(args), name)
            self.assertNotIn('/tmp/x.json', ' '.join(args), name)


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
