#!/usr/bin/env python3
"""Generate `docs/erd.md` from the edge vocabulary and the built catalogue.

The diagram is type-level: one relationship per edge kind, the number of edges
as its label. Entities, kinds, evidence fields and artifact names come from
`llb.catalogue.edges`, the counts from the edge files of a built catalogue, so
the document cannot drift from what the exporters write.

    python3 tools/build_erd.py                       # writes docs/erd.md
    python3 tools/build_erd.py --check               # exit 1 when stale
    python3 tools/build_erd.py --catalogue DIR       # another catalogue build
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from llb.catalogue.edges import (  # noqa: E402
    EDGE_KINDS, ENTITIES, emitted, vocabulary)
from llb.catalogue.format import LOCALES  # noqa: E402

CATALOGUE = Path.home() / '.cache' / 'llb-catalogue'
TARGET = ROOT / 'docs' / 'erd.md'
REFERENCE_LANGUAGE = 'en'


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def artifact_path(catalogue, artifact, language):
    """The concrete file of an artifact name (`edges-<language>.json`)."""
    return Path(catalogue) / artifact.replace('<language>', language)


def counts(catalogue, language):
    """kind -> number of edges, and the kind sets per artifact for the check."""
    result = Counter()
    seen = {}
    artifacts = sorted({kind.artifact for kind in emitted()})
    for artifact in artifacts:
        path = artifact_path(catalogue, artifact, language)
        if not path.is_file():
            continue
        rows = load(path).get('edges') or []
        seen[path.name] = {row['kind'] for row in rows}
        result.update(row['kind'] for row in rows)
    return result, seen


def language_counts(catalogue):
    """Edge counts per language, so a language-dependent kind can be flagged."""
    per_language = {}
    for language in LOCALES:
        per_language[language], _ = counts(catalogue, language)
    return per_language


def node_count(catalogue):
    """Named entities whose count the built catalogue states itself."""
    numbers = {}
    index = Path(catalogue) / 'catalogue.json'
    if index.is_file():
        data = load(index)
        locale = REFERENCE_LANGUAGE
        numbers['quest'] = len((data.get('quests') or {}).get(locale) or [])
        numbers['deed'] = len((data.get('deeds') or {}).get(locale) or [])
        numbers['area'] = len(data.get('area_tree') or {})
    items = Path(catalogue) / 'items.json'
    if items.is_file():
        numbers['item'] = len((load(items).get('items') or {}))
    recipes = Path(catalogue) / 'recipes.json'
    if recipes.is_file():
        numbers['recipe'] = len(load(recipes).get('recipes') or [])
    vendors = Path(catalogue) / 'vendors.json'
    if vendors.is_file():
        numbers['vendor'] = len((load(vendors).get('vendors') or {}))
    sets = Path(catalogue) / 'item-sets.json'
    if sets.is_file():
        numbers['set'] = len(load(sets).get('sets') or {})
    return numbers


def referenced(catalogue):
    """Distinct targets per entity type, for the types without their own file.

    An entity that only exists as the far end of an edge is still countable:
    the numbers below say how many different ids the edges name, not how many
    records a source file holds.
    """
    result = {}
    for artifact in sorted({kind.artifact for kind in emitted()}):
        path = artifact_path(catalogue, artifact, REFERENCE_LANGUAGE)
        if not path.is_file():
            continue
        for row in load(path).get('edges') or []:
            bucket = result.setdefault(row['to']['type'], set())
            bucket.add(row['to']['id'])
    return {key: len(value) for key, value in result.items()}


def number(value):
    return '{:,}'.format(value).replace(',', '.')


def entity_lines(numbers, references):
    lines = ['| Entity | Identifier in the data | Count | Meaning |',
             '|---|---|---|---|']
    for entity in ENTITIES:
        count = numbers.get(entity.key, references.get(entity.key))
        lines.append('| `%s` | %s | %s | %s |' % (
            entity.key, entity.identifier,
            number(count) if count is not None else '—', entity.note))
    return lines


def edge_lines():
    lines = ['| Kind | From | To | Attributes | Artifact | Evidence |',
             '|---|---|---|---|---|---|']
    for kind in EDGE_KINDS:
        artifact = '`%s`' % kind.artifact if kind.artifact else 'not emitted'
        fields = ', '.join('`%s`' % field for field in kind.fields) or '—'
        lines.append('| `%s` | %s | %s | %s | %s | %s |' % (
            kind.name,
            ', '.join('`%s`' % key for key in kind.source),
            ', '.join('`%s`' % key for key in kind.target),
            fields, artifact, kind.evidence))
    return lines


def diagram(per_language):
    """A type-level Mermaid erDiagram; labels carry the English count.

    Cardinalities are not decided yet, so every relation is drawn many-to-many
    and the text above the diagram says so."""
    reference = per_language[REFERENCE_LANGUAGE]
    lines = ['```mermaid', 'erDiagram']
    for kind in emitted():
        label = kind.name
        if reference.get(kind.name):
            label += ' ' + number(reference[kind.name])
        for source in kind.source:
            for target in kind.target:
                lines.append('    %s }o--o{ %s : "%s"' % (
                    source.upper(), target.upper(), label))
    lines.append('```')
    return lines


def document(catalogue):
    per_language = language_counts(catalogue)
    reference = per_language[REFERENCE_LANGUAGE]
    total = sum(reference.values())
    kinds = len(emitted())
    lines = [
        '# Entity–relationship model of the neutral catalogue',
        '',
        '<!-- Generated by tools/build_erd.py. Do not edit by hand. -->',
        '',
        'This document is generated from `llb/catalogue/edges.py` and a built',
        'catalogue. The entity directory and the closed edge vocabulary live in',
        'that module; the numbers come from the edge files of the build, so a new',
        'exporter stage changes this page in the same commit.',
        '',
        '- %d of %d edge kinds are emitted, with %s edges in total (English file).'
        % (kinds, len(vocabulary()), number(total)),
        '- One direction only: an edge names its evidence field, the inverse is',
        '  derived by the consumer.',
        '- Every edge is an id pair plus attributes; names stay in the entity',
        '  records, never in the edge.',
        '',
        '## Types and relations',
        '',
        'Cardinalities are not decided yet. The diagram therefore draws every',
        'relation as many-to-many and carries no claim about optionality.',
        '',
    ]
    lines += diagram(per_language)
    lines += [
        '',
        '## Edge kinds',
        '',
    ]
    lines += edge_lines()
    lines += [
        '',
        '## Entities',
        '',
        'The count is the number of records the built catalogue holds for that',
        'type; a type without its own record file shows how many different ids the',
        'edges name. A dash means neither source knows the type.',
        '',
    ]
    lines += entity_lines(node_count(catalogue), referenced(catalogue))
    lines += [
        '',
        '## Not emitted yet',
        '',
    ]
    for kind in EDGE_KINDS:
        if kind.artifact is None:
            note = kind.note[:1].upper() + kind.note[1:] if kind.note else ''
            lines.append('- `%s` (%s → %s): %s.%s' % (
                kind.name, ', '.join(kind.source), ', '.join(kind.target),
                kind.evidence, (' ' + note + '.') if note else ''))
    differences = [language for language in LOCALES
                   if per_language[language] != reference]
    if differences:
        lines += ['', '## Language note', '',
                  'The English file is the reference. Edge counts of '
                  + ', '.join(differences) + ' differ because a reward or',
                  'detection without a name in that language is not written.']
        for language in differences:
            lines.append('')
            lines.append('| Kind | en | %s |' % language)
            lines.append('|---|---|---|')
            for name in vocabulary():
                if per_language[language].get(name) != reference.get(name):
                    lines.append('| `%s` | %s | %s |' % (
                        name, number(reference.get(name, 0)),
                        number(per_language[language].get(name, 0))))
    lines.append('')
    return '\n'.join(lines)


def check(catalogue, target):
    expected = document(catalogue)
    actual = target.read_text(encoding='utf-8') if target.is_file() else ''
    if expected != actual:
        print('STALE: %s differs from the generated document' % target)
        return 1
    print('ok: %s' % target)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--catalogue', type=Path, default=CATALOGUE)
    parser.add_argument('--target', type=Path, default=TARGET)
    parser.add_argument('--check', action='store_true',
                        help='compare only, do not write')
    args = parser.parse_args()
    if not (args.catalogue / 'catalogue.json').is_file():
        raise SystemExit('catalogue not built: %s' % args.catalogue)
    if args.check:
        return check(args.catalogue, args.target)
    args.target.write_text(document(args.catalogue), encoding='utf-8')
    print('written: %s' % args.target)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
