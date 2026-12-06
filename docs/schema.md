# Output schema (version 1)

Every export writes one directory. The files below are the contract; the Java
backend may be replaced as long as they keep their shape.

## Common rules

- **IDs** are uppercase hex strings, eight digits, as the client spells them
  (`700005C0`). They are stable across languages.
- **Localised values** are objects with `value` (the raw string) and `texts` (one
  entry per requested language). A value that cannot be localised stays a scalar.
- **Unknown library types** appear as `opaque_type` / `display` instead of a
  guessed structure.
- **Markup is not cleaned.** Internal text markers such as `${PLAYERNAME:A|B}`
  and escaped line breaks are kept as decoded; cleanup belongs to the consumer.
- **Partial success is explicit.** `errors.json` lists records that could not be
  decoded; `manifest.json` counts them. A run with errors is never reported as
  complete.

## `manifest.json`

```jsonc
{
  "schema": 1,
  "exported_at": "2026-11-03T…",
  "scope": "supported catalogue",
  "languages": ["en", "de", "fr"],
  "counts": { "quests": 15692, "deeds": 5534, "areas": 2094, "landmarks": 2809 },
  "errors": 0,
  "decoder": { "delta-lotro-dat-utils": "11.13", "sha256": "…" }
}
```

`decoder.sha256` identifies the jar build that produced the output. Two exports
with different decoder hashes are not directly comparable.

## `quests.json` / `deeds.json` / `areas.json` / `landmarks.json`

Arrays of records:

```jsonc
{
  "id": "700005C0",
  "class_index": 1398,
  "title": { "value": "…", "texts": { "en": "…", "de": "…", "fr": "…" } },
  "description": { … },
  "objectives": [ { "index": 1, "text": { … }, "targets": [ … ] } ],
  "properties": { "Quest_QuestTreasureDID": 1879048192, … }
}
```

`properties` holds the decoded property map. Field names are the client's own
(`Quest_QuestTreasureDID`); they are not renamed, because a rename would have to
be maintained per patch.

## `locations.json`

One row per objective target:

```jsonc
{
  "target_id": 1879048192,
  "achievement_id": "700005C0",
  "objective_index": 0,
  "condition_index": 0,
  "keys": ["…"],
  "region": 1, "instance": 0, "cell": 0, "block_x": 0, "block_y": 0,
  "lon": -126.25, "lat": -98.85,
  "xyz": { "x": …, "y": …, "z": … }
}
```

`region`, `instance`, `cell` and the block coordinates belong to the position.
Coordinates from different regions share one numeric space and must not be mixed;
a map attribution is a separate step and is not invented here.

## `texts_<lang>.json`

Localised strings, keyed by record and property path:

```jsonc
{ "id": "700005C0", "property_path": ["description"], "text": "…" }
```

Requesting a language that is not installed fails before anything is written;
there is no silent fallback to another language.

## `raw.jsonl`

One decoded source record per line, unnormalised. This is the file a different
backend would have to reproduce; the normalised files above are derived from it.

## Checks

```sh
python3 exporters/validate_export.py ./out/full-export
python3 -m unittest discover -s tests -p 'test_export_sources.py' -v
```

The validator reports absent or non-finite coordinates and references that point
outside the export. It does not delete them and does not certify map accuracy.
