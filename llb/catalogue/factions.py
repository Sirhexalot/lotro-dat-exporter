"""Factions as the site's reputation data reads them.

The client stores a faction's tier thresholds in an advancement table; tier 1 is
the lowest reputation and the value at that index is what a player must reach.
This module writes name, description, the tier range and one
`required_reputation` per tier.

    python3 -m llb.catalogue.factions \
        --source ../lotro-data/factions-raw.json \
        --output ../lotro-data/factions.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')


def remove_marks(text):
    if text is None or '[' not in text:
        return text
    while True:
        start = text.find('[')
        if start == -1:
            return text
        end = text.find(']', start + 1)
        text = text[:start] if end == -1 else text[:start] + text[end + 1:]
        text = text.strip()


def localized(value):
    if not isinstance(value, dict):
        return {lang: None for lang in LANGUAGES}
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    default = value.get('value')
    return {lang: remove_marks((texts.get(lang) or default or '').strip(' \t\r\n')
                               or None)
            for lang in LANGUAGES}


def build(source, output):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))['factions']
    factions = {}
    for ident, properties in raw.items():
        table = properties.get('advancement')
        if not table:
            continue
        lowest = properties.get('Reputation_LowestTier') or 0
        highest = properties.get('Reputation_HighestTier') or 0
        if not lowest and not highest:
            lowest, highest = 1, len(table) - 1
        tiers = []
        for tier in range(lowest, highest + 1):
            if tier < 0 or tier >= len(table):
                continue
            tiers.append({'tier': tier, 'required_reputation': table[tier]})
        if not tiers:
            continue
        entry = {'id': int(ident, 16),
                 'name': localized(properties.get('Reputation_Faction_Name')),
                 'lowest_tier': lowest,
                 'initial_tier': properties.get('Reputation_Faction_DefaultTier'),
                 'highest_tier': highest,
                 'tiers': tiers}
        description = localized(properties.get('Reputation_Faction_Description'))
        if any(description.values()):
            entry['description'] = description
        factions[ident] = entry
    result = {'schema': SCHEMA, 'generator_version': __version__, 'kind': 'factions', 'count': len(factions),
              'factions': factions}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.new')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    data = Path.home() / 'Developer/Lotro/lotro-data'
    parser.add_argument('--source', type=Path, default=data / 'factions-raw.json')
    parser.add_argument('--output', type=Path, default=data / 'factions.json')
    args = parser.parse_args()
    result = build(args.source, args.output)
    print('factions: %d -> %s' % (result['count'], args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
