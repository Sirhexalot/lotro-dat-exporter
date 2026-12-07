"""Every catalogue output states the tool version that wrote it."""
import json
import tempfile
import unittest
from pathlib import Path

from llb import __version__
from llb.catalogue import all as catalogue_all
from llb.catalogue import format as fmt


class GeneratorVersionTest(unittest.TestCase):
    def test_version_is_a_string(self):
        self.assertIsInstance(__version__, str)
        self.assertRegex(__version__, r'^\d+\.\d+\.\d+')

    def test_edge_files_state_the_version(self):
        records = {language: {'quests': [], 'deeds': []} for language in fmt.LOCALES}
        with tempfile.TemporaryDirectory() as folder:
            fmt.write_edges(folder, records, {language: {} for language in fmt.LOCALES})
            data = json.loads((Path(folder) / 'edges-en.json').read_text(encoding='utf-8'))
        self.assertEqual(data['generator_version'], __version__)

    def test_manifest_states_the_version(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'a.json').write_text('{"kind": "a", "count": 1}',
                                                 encoding='utf-8')
            payload = catalogue_all.manifest(folder, ['a'])
        self.assertEqual(payload['generator_version'], __version__)


if __name__ == '__main__':
    unittest.main()
