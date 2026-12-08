"""Read the crafting professions from the client's own records.

The recipes export knows the profession ids; the client stores each profession's
localized name and description as properties at `id + DBPROPERTIES_OFFSET` in
`client_gamelogic.dat` (`CraftProfession_Name`, `CraftProfession_Description`).

    python3 exporters/export_professions.py \
        --source ../lotro-data/rezepte-2026-12-07/recipes.json \
        --output ../lotro-data/professions-client.json
"""
from __future__ import annotations

import _path  # noqa: F401

import argparse
import json
import sys
from pathlib import Path

from llb.dat.archive import DatArchive
from llb.dat.backend import DatSource
from llb.dat.properties import DBPROPERTIES_OFFSET

CLIENT = Path.home() / 'Applications/Games/Der Herr der Ringe Online'
LANGUAGES = ('de', 'en', 'fr')


def localized(context, value):
    info = value.value if value is not None else None
    if info is None:
        return {language: '' for language in LANGUAGES}
    return {language: (context.text_for(info, language) or '')
            for language in LANGUAGES}


def export(client: Path, source: Path, output: Path) -> dict:
    ids = sorted((json.loads(Path(source).read_text(encoding='utf-8'))
                  .get('professions') or {}))
    rows = {}
    with DatArchive(client / 'client_gamelogic.dat') as archive, \
            DatSource(client, LANGUAGES) as dat:
        for text_id in ids:
            data = archive.read(int(text_id, 16) + DBPROPERTIES_OFFSET)
            if data is None:
                continue
            properties = dat.decoder.decode(data)
            # Crafting professions carry CraftProfession_Name; the vocations
            # (Armourer, Explorer …) carry CraftVocation_Name instead.
            name = properties.get('CraftProfession_Name') or properties.get('CraftVocation_Name')
            description = (properties.get('CraftProfession_Description')
                           or properties.get('CraftVocation_Description'))
            rows[text_id] = {
                'id': text_id,
                'name': localized(dat.context, name),
                'description': localized(dat.context, description),
            }
    payload = {'schema': 1, 'kind': 'professions-client', 'count': len(rows),
               'professions': rows}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                      encoding='utf-8', newline='\n')
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, default=CLIENT)
    parser.add_argument('--source', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data'
                        / 'rezepte-2026-12-07/recipes.json')
    parser.add_argument('--output', type=Path,
                        default=Path.home() / 'Developer/Lotro/lotro-data'
                        / 'professions-client.json')
    args = parser.parse_args()
    payload = export(args.client, args.source, args.output)
    print('professions: %d -> %s' % (payload['count'], args.output))
    return 0


if __name__ == '__main__':
    sys.exit(main())
