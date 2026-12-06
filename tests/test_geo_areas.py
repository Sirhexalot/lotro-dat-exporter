"""Geo areas: the hierarchy against Companion's geoAreas.xml and dungeons.xml."""
import json
import re
import unittest
from pathlib import Path

from llb.catalogue import geo_areas

HERE = Path(__file__).resolve().parents[1]
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
DATA = Path.home() / 'Developer/Lotro/lotro-data'
AREAS = DATA / 'full-dat-en-de-fr-2026-11-03/areas.json'


class GeoAreasTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not AREAS.is_file() or not (LORE / 'geoAreas.xml').is_file():
            raise unittest.SkipTest('area export or lore not present')
        cls.data = geo_areas.build(AREAS, Path('/tmp/geo-areas-test.json'))
        cls.geo = (LORE / 'geoAreas.xml').read_text(encoding='utf-8')

    def test_hierarchy_matches(self):
        for tag, bucket in (('territory', 'territories'), ('area', 'areas')):
            for match in re.finditer(r'<%s\\b([^>]*)>' % tag, self.geo):
                values = dict(re.findall(r'(\\w+)="([^"]*)"', match.group(1)))
                ident = values.get('id')
                if not ident:
                    continue
                entry = self.data[bucket][ident]
                parent = values.get('parentId') or '0'
                ours = entry['region'] if bucket == 'territories' else entry['territory']
                self.assertEqual(str(ours or 0), parent, '%s/%s' % (tag, ident))

    def test_regions_and_dungeons(self):
        self.assertEqual(self.data['counts']['regions'], 5)
        self.assertEqual(self.data['counts']['territories'], 86)
        self.assertEqual(self.data['counts']['areas'], 679)
        self.assertEqual(self.data['counts']['dungeons'], 1324)
        dungeons = (LORE / 'dungeons.xml').read_text(encoding='utf-8')
        for match in re.finditer(r'<dungeon id="(\\d+)" name="([^"]*)"', dungeons):
            ident, name = match.groups()
            self.assertEqual(self.data['dungeons'][ident]['name']['en'], name)
        self.assertEqual(self.data['areas']['1879051236']['name']['de'], 'Gorothlad')

    def test_dungeon_name_keeps_its_subtitle_out(self):
        # "Name\\nSubtitle": the site shows the first line only.
        entry = self.data['dungeons']['1879048440']
        self.assertTrue(entry['name']['en'].startswith("Halbarad's Study"))


if __name__ == '__main__':
    unittest.main()
