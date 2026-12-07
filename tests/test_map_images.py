"""Map image decoding and pixel parity with Companion's Java exporter."""
import json
import os
from contextlib import ExitStack
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'exporters'))

from export_map_images import decode_map_image, image_archives
from llb.dat.archive import DatArchive

CLIENT = Path((ROOT / 'client.txt').read_text(encoding='utf-8').strip())
DEFINITIONS = ROOT.parent / 'lotro-data/map-definitions.json'


def java_reference_paths():
    """Find the Java exporter source and Companion/tool JAR directories."""
    source = ROOT.parent / 'lotro-log-book/dat/MapExport.java'
    companion = Path(os.environ.get(
        'LOTRO_COMPANION_LIB',
        str(ROOT.parent / 'companion/lotro-companion-distrib/lotro-companion/lib')))
    display = Path(os.environ.get(
        'LOTRO_DATDISPLAY_LIB',
        str(ROOT.parent / 'companion/lotro-tools/tools/datDisplay/distrib')))
    return source, companion, display


class MapImagesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_surface.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        cls.source, cls.companion, cls.display = java_reference_paths()
        if not cls.source.is_file() or not cls.companion.is_dir() or not cls.display.is_dir():
            raise unittest.SkipTest('Java MapExport source or Companion JARs not installed')
        definitions = json.loads(DEFINITIONS.read_text(encoding='utf-8'))
        cls.image_id = min(int(row['image']) for row in definitions['maps']
                           if row.get('image'))

    def test_map_record_pixels_match_java_export(self):
        data = None
        with ExitStack() as stack:
            for path in image_archives(CLIENT, 'de'):
                archive = stack.enter_context(DatArchive(path).open())
                data = archive.read(self.image_id)
                if data is not None:
                    break
        self.assertIsNotNone(data, 'map image record not found in client archives')
        python_image = decode_map_image(data)

        with tempfile.TemporaryDirectory(prefix='lotro-map-java-') as tmp:
            temp = Path(tmp)
            classes = temp / 'classes'
            classes.mkdir()
            classpath = '%s/*:%s/*' % (self.companion, self.display)
            subprocess.run(
                ['javac', '-cp', classpath, '-d', str(classes), str(self.source)],
                check=True, capture_output=True, text=True)
            output = temp / 'java'
            subprocess.run(
                ['java', '-cp', '%s:%s' % (classes, classpath), 'MapExport',
                 str(CLIENT), 'de', str(output), str(self.image_id)],
                check=True, capture_output=True, text=True)
            with Image.open(output / ('%d.png' % self.image_id)) as java_image:
                java_image.load()
                self.assertEqual(python_image.size, java_image.size)
                self.assertIsNone(ImageChops.difference(
                    python_image.convert('RGB'), java_image.convert('RGB')).getbbox())


if __name__ == '__main__':
    unittest.main()
