"""Stage 2 for reputation modifiers: the standing bonus a faction grants.

The raw export holds the 69 client modifier records, the 114 faction records
and the faction-to-modifier links. This stage keeps what a page can state:
the modifier's name and description, whether the client marks it VIP-exclusive,
and the tier table with the client's own floating modifier per tier.

The client calls the property "account modifier"; it is a standing bonus that
steps with the reputation tier, not a shared reputation across characters.
The catalogue never renames it to "account-wide".

    python3 -m llb.catalogue.reputation_modifiers \
        --source ../lotro-data/reputation-modifiers-raw.json \
        --output ~/.cache/llb-catalogue/reputation-modifiers.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .names import clean_name
from .. import __version__

SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')


def localized(value):
    if not isinstance(value, dict):
        return None
    texts = value.get('texts') if isinstance(value.get('texts'), dict) else {}
    default = value.get('value')
    result = {}
    for language in LANGUAGES:
        text = clean_name(texts.get(language) or default or '', language)
        result[language] = text or None
    return result if any(result.values()) else None


def tiers_of(properties):
    rows = []
    for entry in properties.get('Reputation_AccountModifier_ModifierList') or []:
        if not isinstance(entry, dict):
            continue
        tier = entry.get('Reputation_AccountModifier_Tier')
        modifier = entry.get('Reputation_AccountModifier_FloatMod')
        if not isinstance(tier, int) or tier <= 0:
            continue
        if not isinstance(modifier, (int, float)) or modifier == 0:
            continue
        rows.append({'tier': tier, 'modifier': round(float(modifier), 4)})
    rows.sort(key=lambda row: row['tier'])
    return rows


def build(source):
    payload = json.loads(Path(source).read_text(encoding='utf-8'))
    modifiers = {}
    for ident, row in sorted((payload.get('modifiers') or {}).items()):
        properties = row.get('properties') or {}
        name = localized(properties.get('AccountModifier_Name'))
        if not name:
            continue
        entry = {'id': int(ident, 16), 'name': name}
        description = localized(properties.get('AccountModifier_Description'))
        if description:
            entry['description'] = description
        if isinstance(properties.get('AccountModifier_IsVIPExclusive'), int):
            entry['vip_exclusive'] = properties['AccountModifier_IsVIPExclusive'] == 1
        if isinstance(properties.get('Reputation_AccountModifier_HighWater_PropertyName'), int):
            entry['high_water_property'] = properties['Reputation_AccountModifier_HighWater_PropertyName']
        tiers = tiers_of(properties)
        if tiers:
            entry['tiers'] = tiers
        modifiers[ident] = entry

    links = {}
    for faction, modifier in sorted((payload.get('links') or {}).items()):
        if modifier in modifiers:
            links['%08X' % int(faction, 16)] = {'modifier': int(modifier, 16)}
    return {'schema': SCHEMA, 'generator_version': __version__,
            'kind': 'reputation-modifiers', 'count': len(modifiers),
            'modifiers': modifiers, 'factions': links,
            'counts': {'modifiers': len(modifiers),
                       'linked_factions': len(links),
                       'vip_exclusive': sum(1 for entry in modifiers.values()
                                            if entry.get('vip_exclusive')),
                       'with_tiers': sum(1 for entry in modifiers.values() if entry.get('tiers')),
                       'tiers': sum(len(entry.get('tiers') or []) for entry in modifiers.values())}}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path,
                        default=Path.home() / '.cache/llb-catalogue/reputation-modifiers.json')
    args = parser.parse_args()
    result = build(args.source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=0) + '\n',
                           encoding='utf-8', newline='\n')
    counts = result['counts']
    print('reputation modifiers: %(modifiers)d, %(linked_factions)d factions, '
          '%(vip_exclusive)d VIP-exclusive, %(tiers)d tier steps' % counts)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
