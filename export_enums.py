"""Read the client's category enums from the DAT (stage 1 for labels).

`EnumExport.java` reads the enum tables 587202585 (QuestCategory),
587202588 (AccomplishmentUITab), 587202775 (MapNoteType), 587203433
(TraitTreeType), 587203489 (TraitTreeBranchType), 587203310 (TraitGroup),
587203438 (TraitTreeCell), 587202663 (ItemQuality), 587202600 (DamageType),
587202810 (ItemSturdiness), 587202614 (ItemClass) and 587202636
(EquipmentCategory) with every installed language. The names are not item
properties, so they are not part of `export_sources.py`. Entries without a
string table (trait cells) keep their literal name.

    python3 export_enums.py \
        --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
        --libraries "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib" \
        --output ../lotro-data/enums/enum-names.json
"""
from __future__ import annotations

import argparse
import os
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--libraries', type=Path, required=True)
    parser.add_argument('--languages', default='en,de,fr')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    jars = []
    for stem in ('delta-lotro-dat-utils', 'delta-common', 'delta-json', 'slf4j-api'):
        matches = list(args.libraries.glob(stem + '-[0-9]*.jar'))
        if len(matches) != 1:
            raise SystemExit('Need exactly one %s jar in %s' % (stem, args.libraries))
        jars.append(str(matches[0].resolve()))
    classpath = os.pathsep.join(jars)
    with tempfile.TemporaryDirectory(prefix='lotro-enums-') as folder:
        work = Path(folder)
        subprocess.run(['javac', '--release', '8', '-cp', classpath, '-d', str(work),
                        str(HERE / 'EnumExport.java')], check=True)
        subprocess.run(['java', '-cp', str(work) + os.pathsep + classpath,
                        'EnumExport', str(args.client), args.languages, str(args.output)],
                       check=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
