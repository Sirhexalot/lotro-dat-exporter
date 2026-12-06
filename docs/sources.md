# Catalogue sources

One row per output field: where it comes from and whether the catalogue stores
it or derives it. This file grows with every entity. A field that is not listed
is not part of the neutral catalogue.

## Item (`items.json`)

Source: `items-2026-11-08/items.json` of the DAT export (the `export_items.py`
stage), read by `lotro_dat_exporter.catalogue.items`.

| Catalogue field | Source | Stored / derived |
|---|---|---|
| `name` | `n` (per language) | stored |
| `description` | `d` (per language) | stored |
| `quality` | `q` | stored |
| `item_level` | `l` | stored |
| `min_level` | `ml` | stored |
| `category` | `c` | stored |
| `slot` | `s` | stored |
| `armour_type` | `at` | stored |
| `weapon_type` | `wt` | stored |
| `damage_type` | `dt` | stored |
| `icon` | `ic` | stored |
| `armour` | `ar` | stored |
| `dps` | `dps` | stored |
| `max_damage` | `dmg` | stored |
| `weapon_speed` | `spd` | stored |
| `bind_mode` | `b` | stored |
| `unique` | `u` | stored |
| `scalable` | `x` | stored (derived by the export from the progression) |
| `stats` | `m` (`[stat id, value]`) | stored (values derived from the progression and item level by the export) |
| `set_id` | `set` | stored |
| `scaling_min_level` | `sm` | stored |
| `scaling_max_level` | `sx` | stored |
| `required_class` | `rc` | stored |
| `required_profession` | `rp` | stored |
| `essence_slots` | `es` | stored |
| `max_level` | `xl` | stored |

The script renames keys and keeps every value; `tests/test_items.py` proves a
lossless round trip over all 152,088 items.

### Recipe (`recipes.json`)

Source: `rezepte-2026-11-06/recipes.json`, read by
`lotro_dat_exporter.catalogue.recipes`.

| Catalogue field | Source | Stored / derived |
|---|---|---|
| `id` | `id` | stored |
| `result` | `r` (`[item id, quantity]`) | stored |
| `critical_result` | `cr` | stored |
| `profession` | `p` | stored |
| `tier` | `t` | stored |
| `category` | `c` | stored |
| `critical_chance` | `ch` | stored |
| `duration` | `ti` | stored |
| `ingredients` | `i` (`[item id, quantity]`) | stored |
| `optional_ingredients` | `o` (`[item id, quantity, chance]`) | stored |
| item `name` | `items[].n` | stored |
| item `quality` / `item_level` | `items[].q` / `.l` | stored |
| `professions` / `tiers` / `categories` | same keys | stored (labels per language) |

Migrated: `build_rezepte.py` (`web/rezepte-<lang>.js` identical in DE/EN/FR) and
`build_items.py` (`daten/items.json` identical).

Recipe edges (`recipe-edges.json`): `result` (normal and critical, `r`/`cr`) and
`ingredient` (required `i`, optional `o` with `optional: true`) — 41,488 edges.
The MCP recipe index reads the finished `web/rezepte-<lang>.js`.

## Item stats (`item-stats.json`)

Source: `items-stats-2026-11-08/items-stats.json`, read by
`lotro_dat_exporter.catalogue.item_stats`.

| Catalogue field | Source | Stored / derived |
|---|---|---|
| `item_level` | `l` | stored |
| `stats` | `s` (`[stat key, value]`) | stored (exporter derives the values) |
| `labels` | `labels` (per language) | stored |

Migrated: `build_ratwerte.py` (advisor values, equality ignoring the build
timestamp) and `build_php_data.py`/`php_viewmodel.py` (`phpdata` identical in
DE/EN/FR).

### Item edges (`item-edges.json`)

| kind | from | to | source |
|---|---|---|---|
| `requires_level` | item | level | `ml` |
| `requires_class` | item | class | `rc` |
| `part_of` | item | set | `set` |

192,099 edges; one direction, ids only, vocabulary closed. `sold_by`,
`bartered_for`, `dropped_in` and `grants` follow with the vendor, barter, chest
and title stages.

### Consumers moved to the neutral item file

| Consumer | Output | Equality |
|---|---|---|
| `lotro-log-book/build_items.py` | `daten/items.json` | byte-identical |
| `lotro-log-book/build_gegenstandssuche.py` | `web/gegenstaende-<lang>.js` | identical, DE/EN/FR |
| `lotro-log-book/tools/build_gegenstand_erkennung.py` | `daten/gegenstand-erkennung.json`, `web/erkennung/<lang>/` | old code == new code on current inputs |
| `lotro-log-book/tools/build_tauschwaren.py` | `daten/tauschwaren.json` | old code == new code on current inputs |
| `lotro-log-book/tools/build_php_data.py` + `tools/php_viewmodel.py` | `phpdata` item page models | identical in DE/EN/FR (only sitemap dates differ) |

The last two stored artefacts in the repository were stale relative to
`daten/items.json`/`daten/haendler.json`; the comparison therefore runs the old
code and the new code on the same current inputs instead of comparing against a
stale file.

### Still reading the raw export

- `lotro-log-book/tools/gegenstand_luecken.py` – diagnostic report only.
- `lotro-log-book/tools/build_ratwerte.py` – reads `items-stats.json`, a
  separate stat source (the stat curves belong to the item-stats stage).
