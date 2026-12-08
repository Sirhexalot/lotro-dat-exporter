"""Stage 1 for barter: who trades what, read from the client.

A barterer is an NPC (class 1724) with `Barter_ProfileArray`; each profile
(class 1943) carries `Barter_ItemListArray`, one entry per offer. An entry is a
flat list: the prices first, the reward last. Every offer in the client has
exactly one reward, which is what makes that rule safe.

    python3 exporters/export_barter.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --inventory ../lotro-data/full-dat-en-de-fr-2026-11-03/inventory.tsv \
        --output ../lotro-data/barter-raw.json
"""
import _path  # noqa: F401  (repository root on sys.path)

import argparse
import json
import sys
from pathlib import Path

from llb.catalogue.names import clean_name
from llb.dat.backend import DatSource

NPC_CLASS = 1724
LANGUAGES = ('de', 'en', 'fr')


def identifier(raw) -> str:
    try:
        return '%08X' % (int(raw) & 0xffffffff)
    except (TypeError, ValueError):
        return ''


def inventory_ids(path: Path, wanted: set[int]) -> list[str]:
    ids = []
    for line in path.read_text(encoding='utf-8').splitlines():
        parts = line.split()
        if len(parts) >= 2 and int(parts[1]) in wanted:
            ids.append(parts[0].upper())
    return ids


def texts(value) -> dict[str, str]:
    """A localized string property as ``{language: clean text}``."""
    if not isinstance(value, dict):
        return {}
    rows = value.get('texts') or {}
    return {language: clean_name(text, language)
            for language, text in rows.items() if isinstance(text, str) and text.strip()}


def offer(entry: list) -> dict | None:
    """One offer: the prices first, the reward last (item or reputation)."""
    parts = [part for part in entry if isinstance(part, dict)]
    if not parts:
        return None
    prices = []
    for part in parts[:-1]:
        item = part.get('Barter_Item')
        if not item:
            continue
        table = part.get('Barter_ItemQuantity_LookupTable')
        if table:
            # The price grows with a level; the curve is kept, not a guessed number.
            prices.append([identifier(item), None, identifier(table)])
        else:
            prices.append([identifier(item), int(part.get('Barter_ItemQuantity') or 1)])
    reward = parts[-1]
    if reward.get('Barter_ReputationFaction'):
        return {'give': prices,
                'reputation': [[identifier(reward['Barter_ReputationFaction']),
                                int(reward.get('Barter_ReputationRewardTier') or 1)]]}
    if not reward.get('Barter_Item'):
        return None
    return {'give': prices,
            'receive': [[identifier(reward['Barter_Item']),
                         int(reward.get('Barter_ItemQuantity') or 1)]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()

    npc_ids = inventory_ids(args.inventory, {NPC_CLASS})
    if not npc_ids:
        raise SystemExit('inventory has no NPC records')

    vendors, profiles_seen = {}, set()
    with DatSource(args.client, LANGUAGES) as source:
        for position, raw in enumerate(npc_ids, 1):
            text, _ = source.record(int(raw, 16))
            if text is None:
                continue
            properties = json.loads(text).get('properties') or {}
            profile_ids = [identifier(value) for value in properties.get('Barter_ProfileArray') or []]
            if not profile_ids:
                continue
            classes = properties.get('Usage_RequiredClassList') or []
            vendors[raw] = {
                'name': texts(properties.get('Name')),
                'title': texts(properties.get('OccupationTitle')),
                'class_code': int(classes[0]) if classes else int(properties.get('SkillTrainer_Class') or 0),
                'profiles': profile_ids,
            }
            profiles_seen.update(profile_ids)
            if position % 2000 == 0:
                print('%d/%d NPCs, %d barterers' % (position, len(npc_ids), len(vendors)),
                      file=sys.stderr)

        profiles = {}
        for raw in sorted(profiles_seen):
            text, _ = source.record(int(raw, 16))
            if text is None:
                continue
            properties = json.loads(text).get('properties') or {}
            offers = [offer(entry) for entry in properties.get('Barter_ItemListArray') or []]
            offers = [entry for entry in offers if entry]
            profiles[raw] = {'name': texts(properties.get('Barter_Profile_Name')),
                             'offers': offers}

    result = {'schema': 1, 'kind': 'barter-raw', 'languages': list(LANGUAGES),
              'vendors': vendors, 'profiles': profiles}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_name(args.output.name + '.new')
    temporary.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                         encoding='utf-8', newline='\n')
    temporary.replace(args.output)
    offers = sum(len(profile['offers']) for profile in profiles.values())
    print('barterers: %d, profiles: %d, offers: %d -> %s'
          % (len(vendors), len(profiles), offers, args.output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
