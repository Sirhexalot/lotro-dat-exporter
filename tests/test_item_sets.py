"""The client set catalogue must match names, members and bonuses."""
import html
import json
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from lotro_dat_exporter.catalogue import item_sets

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LIBRARIES = Path('/Users/adrian/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
STATS = Path.home() / 'Developer/Lotro/lotro-data/stats.json'
DATA = Path.home() / 'Developer/Lotro/lotro-data'


OPS = {5: 'SET', 6: 'SUBSTRACT', 8: 'MULTIPLY'}
# Six sets differ only in the description-override marker: the client writes "-"
# (no description) where the raw record still carries an empty localisable key.
# The displayed text is empty in both cases.
OVERRIDE_MARKER_DRIFT = {'70035076', '70035086', '70035092', '70035096',
                         '700350A6', '70043717'}


def expected_bonuses(element):
    result = []
    for bonus in element.findall('bonus'):
        entries = []
        for row in bonus:
            result_attrs = tuple(row.attrib.items())
            entries.append((row.tag,) + result_attrs)
        result.append((int(bonus.get('nbItems')), entries))
    return result


def actual_bonuses(entry, effects):
    result = []
    for bonus in entry['bonuses']:
        entries = []
        for mod in bonus['mods']:
            if mod['kind'] == 'special_effect':
                entries.append(('specialEffect', ('label', mod.get('label_key'))))
                continue
            attrs = [('name', mod['stat'])]
            if OPS.get(mod.get('operation')):
                attrs.append(('operator', OPS[mod['operation']]))
            if mod.get('description_override_key'):
                attrs.append(('descriptionOverride', mod['description_override_key']))
            if mod.get('constant') is not None:
                from lotro_dat_exporter.catalogue.item_meta import java_float
                attrs.append(('constant', java_float(mod['constant'])))
            if mod.get('value') is not None:
                attrs.append(('value', mod['value']))
            if mod.get('progression'):
                attrs.append(('scaling', str(int(mod['progression'], 16))))
            entries.append(('stat',) + tuple(attrs))
        for effect in bonus.get('effects') or []:
            attrs = [('id', str(effect['id']))]
            name = effects.get(str(effect['id']), {}).get('name', {}).get('en')
            if name:
                attrs.append(('name', name))
            entries.append(('effect',) + tuple(attrs))
        result.append((bonus['count'], entries))
    return result


def _normalize_override(bonuses):
    out = []
    for count, entries in bonuses:
        rows = []
        for entry in entries:
            tag, attrs = entry[0], entry[1:]
            rows.append((tag, tuple((key, '-' if key == 'descriptionOverride' else value)
                                    for key, value in attrs)))
        out.append((count, rows))
    return out


class ItemSetsTest(unittest.TestCase):
    def test_count_and_names(self):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            self.skipTest('LOTRO client not installed')
        if not LIBRARIES.is_dir() or not STATS.is_file():
            self.skipTest('jars or stats not present')
        with tempfile.TemporaryDirectory() as folder:
            raw = Path(folder) / 'sets-raw.jsonl'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_item_sets.py'),
                            '--client', str(CLIENT), '--libraries', str(LIBRARIES),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            neutral = item_sets.build(raw, STATS, Path(folder) / 'item-sets.json',
                                      DATA / 'items-meta.json')
        self.assertEqual(neutral['count'], 2223)
        effects = {str(entry['id']): entry for entry in
                   json.loads((Path.home() / 'Developer/Lotro/lotro-data/effects.json')
                              .read_text(encoding='utf-8'))['effects']}
        sets_xml = {element.get('id'): element for element in
                    ET.parse(LORE / 'sets.xml').getroot()}
        for ident, entry in ((entry['id'], entry) for entry in neutral['sets']):
            element = sets_xml[str(int(ident, 16))]
            expected = expected_bonuses(element)
            actual = actual_bonuses(entry, effects)
            if ident in OVERRIDE_MARKER_DRIFT:
                expected = _normalize_override(expected)
                actual = _normalize_override(actual)
            self.assertEqual(actual, expected, ident)
        by_id = {entry['id']: entry for entry in neutral['sets']}
        for lang in ('de', 'en', 'fr'):
            path = LORE / 'labels' / lang / 'itemsSets.xml'
            if not path.is_file():
                continue
            labels = {}
            for key, value in re.findall(r'<label key="(-?\d+)" value="([^"]*)"',
                                         path.read_text(encoding='utf-8')):
                text = html.unescape(value).replace('&#10;', '\n').split('\n', 1)[0]
                labels['%08X' % int(key)] = text
            differences = [ident for ident, text in labels.items()
                           if ident in by_id
                           and text != (by_id[ident]['name'].get(lang) or '').split('\n')[0]]
            self.assertEqual(differences, [], '%s names differ: %s' % (lang, differences[:3]))


if __name__ == '__main__':
    unittest.main()
