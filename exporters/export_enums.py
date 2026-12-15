"""Read the client's category enums (labels for the catalogue).

The tables are 587202585 (QuestCategory), 587202588 (AccomplishmentUITab),
587202775 (MapNoteType), 587203433 (TraitTreeType), 587203489
(TraitTreeBranchType), 587203310 (TraitGroup), 587203438 (TraitTreeCell),
587202663 (ItemQuality), 587202600 (DamageType), 587202810 (ItemSturdiness),
587202659 (CraftTier), 587202661 (CraftingUICategory),
587202614 (ItemClass), 587202636 (EquipmentCategory), 587202574 (CharacterClass,
the client's agent class table), 587202586 (SkillCategory), 587202682 (TitleCategory),
587202883 (TitleExclusionGroup), 587203638 (AllegianceGroup), 587203159
(HouseType), the creature classification 587202570 (Genus), 587202571
(Species), 587202572 (SubSpecies), 587202573 (Alignment) and 587202575
(ClassificationFilter), the landmark discoverable map-note enum 587202671
(MapNoteDiscoverable) and the hobby bird type enum 587203737 (HobbyBirdType).
Names come from every installed language; entries without a string table keep
their literal name (the map-note and bird-type tables are literal identifiers).

    python3 exporters/export_enums.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --output ../lotro-data/enums/enum-names.json
"""
from __future__ import annotations

import _path  # noqa: F401  (repository root on sys.path)

import argparse
from pathlib import Path

from llb.dat.backend import DatSource
from llb.dat.enums import load_enum_entries
from llb.dat.jsonout import json_string
from llb.dat.strings import TextContext

ENUMS = [
    (587202585, 'QuestCategory'),
    (587202588, 'AccomplishmentUITab'),
    (587202775, 'MapNoteType'),
    (587203433, 'TraitTreeType'),
    (587203489, 'TraitTreeBranchType'),
    (587203310, 'TraitGroup'),
    (587203438, 'TraitTreeCell'),
    (587202663, 'ItemQuality'),
    (587202600, 'DamageType'),
    (587202810, 'ItemSturdiness'),
    (587202659, 'CraftTier'),
    (587202661, 'CraftingUICategory'),
    (587202614, 'ItemClass'),
    (587202636, 'EquipmentCategory'),
    (587202574, 'CharacterClass'),
    (587202586, 'SkillCategory'),
    (587202570, 'Genus'),
    (587202571, 'Species'),
    (587202572, 'SubSpecies'),
    (587202573, 'Alignment'),
    (587202575, 'ClassificationFilter'),
    (587202682, 'TitleCategory'),
    (587202883, 'TitleExclusionGroup'),
    (587203638, 'AllegianceGroup'),
    (587203159, 'HouseType'),
    (587202671, 'MapNoteDiscoverable'),
    (587203737, 'HobbyBirdType'),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, default=None,
                        help='Unused; the reader is Python now')
    parser.add_argument('--languages', default='en,de,fr')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    languages = args.languages.split(',')

    with DatSource(args.client, languages) as source:
        # The backend builds formats with the English table, as the Java tool did.
        default = 'en' if 'en' in source.managers else languages[0]
        context = TextContext(source.managers, source.context.known, default)
        archive = source.archive_for(ENUMS[0][0])
        out = ['{\n']
        for position, (data_id, name) in enumerate(ENUMS):
            entries = load_enum_entries(archive, data_id, context)
            out.append('  %s: {\n' % json_string(name))
            keys = sorted(entries)
            for index, key in enumerate(keys):
                entry = entries[key]
                fields = []
                for locale in sorted(languages):
                    text = entry.text if entry.info is None else context.text_for(entry.info, locale)
                    fields.append('%s: %s' % (json_string(locale),
                                              'null' if text is None else json_string(text)))
                out.append('    %s: {%s}%s\n' % (json_string(str(key)), ', '.join(fields),
                                                 ',' if index + 1 < len(keys) else ''))
            out.append('  }%s\n' % (',' if position + 1 < len(ENUMS) else ''))
        out.append('}\n')

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(''.join(out), encoding='utf-8', newline='\n')
    print('written %s' % args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
