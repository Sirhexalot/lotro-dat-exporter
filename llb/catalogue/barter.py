"""Barter vendors and their offers: from the client export, XML as fallback.

The normal path is ``build_from_export``: ``exporters/export_barter.py`` reads
the client's NPC records (class 1724) and their profiles (class 1943) and
``vendors.py`` joins them. Names, occupation titles and profile names already
arrive in DE/EN/FR, so no label files are read.

A price that scales with a level keeps its curve instead of a guessed number:
``[item, null, table]``. A fixed price is ``[item, quantity]``.

``build`` still reads the Companion's ``barters.xml`` as a fallback and is the
parity reference for the tests. The file is flat: ``<barterers>`` holds the
vendors with references to profile ids, next to the profile definitions with
the actual offers. One profile hangs on several vendors of the same profession,
so the offers stand once on the profile and not on every vendor.

    python3 -m llb.catalogue.barter --ziel /tmp/barter.json
"""
from __future__ import annotations

import argparse
import json
import xml.etree.ElementTree as ET
from pathlib import Path

LANGUAGES = ('de', 'en', 'fr')
DEFAULT_SOURCE = (Path.home() / 'Developer' / 'Lotro' / 'companion' / 'lotro-data'
                  / 'lore' / 'barters.xml')
DEFAULT_LORE = Path('/Users/adrian/Applications/LOTRO-Companion-Test/LotRO Companion'
                    '/app/data/lore')
SCHEMA = 1


def identifier(raw) -> str:
    """A game id as the eight-digit identifier used across the catalogue."""
    try:
        return '%08X' % (int(raw) & 0xffffffff)
    except (TypeError, ValueError):
        return ''


def quantity(raw) -> int:
    try:
        value = int(raw or 1)
    except (TypeError, ValueError):
        return 1
    return value if value > 0 else 1


def side(node, tag: str, field: str = 'id') -> list:
    """The items of one side of an offer as ``[id, quantity]``."""
    rows = []
    for entry in node.findall(tag):
        ident = identifier(entry.get(field))
        if ident:
            rows.append([ident, quantity(entry.get('quantity'))])
    return rows


def offer(node) -> dict:
    """One ``<barterEntry>``: price, good and - rarely - reputation instead of a good."""
    data = {'give': side(node, 'give'), 'receive': side(node, 'receive')}
    reputation = side(node, 'receiveReputation', 'factionId')
    if reputation:
        data['reputation'] = reputation
    return data


def read(source: Path) -> tuple[dict, dict]:
    """Vendors and profiles from the XML file.

    A profile occurs twice: as a definition with offers and as an empty
    reference in the vendor. They are told apart by the child nodes, not by the
    name - 392 profiles carry no name and are valid anyway.
    """
    vendors, profiles = {}, {}
    for _, node in ET.iterparse(source):
        if node.tag == 'barterProfile':
            if len(node):
                ident = identifier(node.get('profileId'))
                if ident:
                    profiles[ident] = {
                        'name': (node.get('name') or '').strip(),
                        'offers': [offer(entry) for entry in node.findall('barterEntry')],
                    }
                node.clear()
        elif node.tag == 'barterer':
            ident = identifier(node.get('id'))
            if ident:
                vendors[ident] = {
                    'name': (node.get('name') or '').strip(),
                    'title': (node.get('title') or '').strip(),
                    'class': (node.get('requiredClass') or '').strip(),
                    'profiles': [identifier(part.get('profileId'))
                                 for part in node.iter('barterProfile')
                                 if part.get('profileId')],
                }
            node.clear()
    return vendors, profiles


def texts(path: Path) -> dict:
    """Identifier -> text from one of the client's label files."""
    path = Path(path)
    if not path.is_file():
        return {}
    result = {}
    for _, node in ET.iterparse(path):
        if node.tag != 'label':
            continue
        ident = identifier(node.get('key'))
        if ident and node.get('value'):
            result[ident] = node.get('value').strip()
        node.clear()
    return result


def item_names(ids: set[str], lore: Path = DEFAULT_LORE) -> dict:
    """DE/EN/FR names of the price items from the client labels."""
    result = {ident: {} for ident in ids}
    for language in LANGUAGES:
        for ident, text in texts(Path(lore) / 'labels' / language / 'items.xml').items():
            if ident in result:
                result[ident][language] = text
    return result


def profile_names(profiles: dict, lore: Path = DEFAULT_LORE) -> None:
    """Replace the English profile name with its three language versions.

    Without a translation a page stays empty instead of English: the source is
    an English developer name, not something to show a player.
    """
    translated = {}
    for language in LANGUAGES:
        for ident, text in texts(Path(lore) / 'labels' / language / 'barterers.xml').items():
            translated.setdefault(ident, {})[language] = text
    for ident, profile in profiles.items():
        raw = profile.get('name') or ''
        texts_ = translated.get(ident) or {}
        profile['name'] = {language: texts_.get(language) or (raw if language == 'en' else '')
                           for language in LANGUAGES}


def build_from_export(raw_path: Path, items_path: Path | None = None) -> dict:
    """The barter stock from the client export (``exporters/export_barter.py``).

    Prices that scale with a level keep their curve instead of a guessed number:
    ``[item, None, table_id]``. Everything else is ``[item, quantity]``.
    """
    raw = json.loads(Path(raw_path).read_text(encoding='utf-8'))
    # The client ships a "Test Bestower" barterer that Companion leaves out of
    # its file; the same rule keeps the neutral data clean.
    vendors = {ident: row for ident, row in raw['vendors'].items()
               if not any(str(text).lower().startswith('test ')
                          for text in (row.get('name') or {}).values())}
    referenced = {profile for row in vendors.values() for profile in row['profiles']}
    profiles = {ident: {'name': row.get('name') or {},
                        'offers': row.get('offers') or [],
                        # Access requirements of the list (faction, tier, level,
                        # world event, quests), evidence only; absent when the
                        # client states none.
                        'requires': row.get('requires') or {}}
                for ident, row in raw['profiles'].items() if ident in referenced}
    names = {}
    if items_path is not None and Path(items_path).is_file():
        catalogue = json.loads(Path(items_path).read_text(encoding='utf-8'))
        items = catalogue.get('items') or {}
        prices = {part[0] for profile in profiles.values()
                  for offer in profile['offers'] for part in offer['give']}
        # Sorted: the price ids come from a set, and an unordered map would
        # change the file's bytes on every process without changing its data.
        for ident in sorted(prices):
            row = items.get(ident) if isinstance(items, dict) else None
            if row and isinstance(row.get('name'), dict):
                names[ident] = row['name']
    return {'schema': SCHEMA, 'source': 'client', 'vendors': vendors,
            'profiles': profiles, 'names': names,
            # Names and titles of every barterer, so a consumer can label a
            # barter row whose vendor has no catalogue page.
            'vendor_texts': {ident: {'name': row.get('name') or {},
                                     'title': row.get('title') or {}}
                             for ident, row in vendors.items()}}


def build(source: Path = DEFAULT_SOURCE, lore: Path = DEFAULT_LORE) -> dict:
    """The barter stock as one record: vendors, profiles and price names."""
    vendors, profiles = read(Path(source))
    profile_names(profiles, lore)
    prices = {ident for profile in profiles.values()
              for entry in profile['offers'] for ident, _ in entry['give']}
    return {
        'schema': SCHEMA,
        'vendors': vendors,
        'profiles': profiles,
        'names': item_names(prices, lore),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--quelle', '--source', dest='source', type=Path, default=DEFAULT_SOURCE)
    parser.add_argument('--lore', type=Path, default=DEFAULT_LORE)
    parser.add_argument('--ziel', '--output', dest='target', type=Path, default=None)
    options = parser.parse_args()
    if not options.source.is_file():
        raise SystemExit('MISSING %s' % options.source)
    data = build(options.source, options.lore)
    offers = [entry for profile in data['profiles'].values() for entry in profile['offers']]
    print('Händler: %d · Profile: %d · Angebote: %d'
          % (len(data['vendors']), len(data['profiles']), len(offers)))
    if options.target is not None:
        options.target.parent.mkdir(parents=True, exist_ok=True)
        options.target.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')),
                                  encoding='utf-8', newline='\n')
        print('Geschrieben: %s' % options.target)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
