"""Add the quests and deeds that target each mob, from the catalogue's edges.

`llb.catalogue.mobs` runs before `catalogue`, because the catalogue stage checks
every `targets` edge against `mobs.json`. Writing the reverse lists back into
`mobs.json` inside the mob stage would make the two stages cyclic, and reading
the raw quest/deed export again would duplicate the catalogue's target rule.

This small post-catalogue stage reads the already-written `edges-en.json`
(`kind: targets`; the edge ids are language-neutral and the three locale files
carry the same rows) and adds the convenience fields `quests` and `deeds` to
`mobs.json`: sorted lists of the visible quest and deed ids whose objective
names that creature. It does not evaluate objectives or duplicates any edge
rule: the edge projection stays the one place that decides targets, objectives
and unresolved creatures.

    python3 -m llb.catalogue.mob_targets \\
        --mobs ~/.cache/llb-catalogue/mobs.json \\
        --edges ~/.cache/llb-catalogue/edges-en.json \\
        --output ~/.cache/llb-catalogue/mobs.json
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from .. import __version__

SCHEMA = 1


def collect(edges):
    """mob id -> {'quest': set, 'deed': set} from the `targets` edges only."""
    found = defaultdict(lambda: {'quest': set(), 'deed': set()})
    for edge in edges.get('edges') or []:
        if edge.get('kind') != 'targets':
            continue
        source = edge.get('from') or {}
        target = edge.get('to') or {}
        kind = source.get('type')
        if kind not in ('quest', 'deed') or target.get('type') != 'mob':
            continue
        mob = str(target.get('id') or '').upper()
        ident = source.get('id')
        if mob and ident:
            found[mob][kind].add(ident)
    return found


def build(mobs_path, edges_path, output=None):
    mobs_path = Path(mobs_path)
    payload = json.loads(mobs_path.read_text(encoding='utf-8'))
    edges = json.loads(Path(edges_path).read_text(encoding='utf-8'))
    found = collect(edges)
    mobs = payload.get('mobs') or {}
    for mob_id, lists in found.items():
        entry = mobs.get(mob_id)
        if entry is None:
            # The catalogue stage already reports creatures missing from
            # mobs.json as unresolved; never invent a mob row here.
            continue
        quests = sorted(lists['quest'])
        deeds = sorted(lists['deed'])
        if quests:
            entry['quests'] = quests
        if deeds:
            entry['deeds'] = deeds
    counts = payload.setdefault('counts', {})
    counts['with_targets'] = sum(1 for entry in mobs.values()
                                 if entry.get('quests') or entry.get('deeds'))
    counts['with_quests'] = sum(1 for entry in mobs.values() if entry.get('quests'))
    counts['with_deeds'] = sum(1 for entry in mobs.values() if entry.get('deeds'))
    counts['quest_links'] = sum(len(entry.get('quests') or [])
                                for entry in mobs.values())
    counts['deed_links'] = sum(len(entry.get('deeds') or [])
                               for entry in mobs.values())
    target = Path(output) if output is not None else mobs_path
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + '.new')
    temp.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8', newline='\n')
    temp.replace(target)
    return payload


def main():
    cache = Path.home() / '.cache/llb-catalogue'
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--mobs', type=Path, default=cache / 'mobs.json')
    parser.add_argument('--edges', type=Path, default=cache / 'edges-en.json')
    parser.add_argument('--output', type=Path, default=None,
                        help='default: rewrite --mobs')
    args = parser.parse_args()
    payload = build(args.mobs, args.edges, args.output)
    counts = payload['counts']
    print('mob targets: %d with quests, %d with deeds, %d quest links, %d deed links'
          % (counts['with_quests'], counts['with_deeds'],
             counts['quest_links'], counts['deed_links']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
