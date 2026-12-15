# Development and reference

How the exporter works, what it extracts and how to check it. For the
step-by-step install on Windows see the [README](../README.md).

Reads the Lord of the Rings Online client's `.dat` files and writes normalised
JSON: quests, deeds, items, recipes, rewards, vendors, geography, landmarks and
every recorded position of NPCs, creatures and objects.

No LOTRO Companion application is involved. You point it at your own game
installation; it never touches a running client, your character data or the
network.

The DAT decoder was originally Damien Morcellet's `delta-*` library, the same one
LOTRO Companion uses. Its archive, property and string layers are ported to
Python in `llb/dat/`; a few Java front-ends remain for tables that
are not ported yet (see below).

## Requirements

- **Python 3.9+**
- **A LOTRO client directory** with the `.dat` archives, and the language
  archives you want (`client_local_DE.dat`, `client_local_FR.dat`, …)

Nothing else: no Java, no Maven, no Companion installation, no database.

## Quick start

```sh
# 1. what is in the archives? (read-only, writes an inventory.tsv)
python3 tools/dat_inventory.py --client "/path/to/LOTRO" > inventory.tsv

# 2. export the supported catalogue for three languages
python3 exporters/export_sources.py \
  --client "/path/to/LOTRO" \
  --discover \
  --languages en de fr \
  --output ./out/full-export
```

The output directory must not exist yet. Every requested language archive has to
be installed; a missing one fails before anything is written.

## What it extracts

One row per exporter. `Writes` names the neutral file the catalogue and the
website read; where a `llb.catalogue.*` module assembles it from a raw dump, the
module is named. Field-level sources and the stored/derived decision for every
column: [`sources.md`](sources.md).

### Quests, deeds, geography

| Exporter | Writes | Content |
|---|---|---|
| `exporters/export_sources.py` | `quests.json`, `deeds.json`, `areas.json`, `landmarks.json`, `locations.json`, `raw.jsonl`, `texts_<lang>.json`, `errors.json`, `manifest.json` | quests and deeds with objectives, prerequisites and text; geography; landmarks; every target position |
| `exporters/export_rewards.py` | `rewards.json` | what quests and deeds grant: items, titles, virtues, traits, emotes |
| `exporters/export_quest_givers.py` | `quest-giver-names.json` | name, class, occupation and gender of every quest bestower |
| `exporters/export_deed_requirements.py` | `deed-requirements.json` | class and race requirements of deeds, from the client's own directories |
| `exporters/export_milestones.py` | `milestones.json` (via `catalogue/milestones.py`) | milestone and hunter camp site names, placements, content layers and area IDs |
| `exporters/export_npcs.py` | `npcs.json` (via `catalogue/npcs.py`) | every NPC with services, quests, placements and area IDs |
| `exporters/export_item_icons.py` | `../lotro-data/item-icons/*.png` | decoded 32×32 icons for items; `--kind mounts` adds the mount skill icons |

### Items

| Exporter | Writes | Content |
|---|---|---|
| `exporters/export_items.py` | `items.json` | items with names, categories, slots, requirements |
| `exporters/export_item_details.py` | `item-details.json` | values, sources, vendors per item |
| `exporters/export_item_meta.py` | `items-meta.json` (via `catalogue/item_meta.py`) | every record of the 17 item classes |
| `exporters/export_item_stats.py` | `item-stats.json` | stat bonuses and their curves per item |
| `exporters/export_item_sets.py` | `item-sets.json` (via `catalogue/item_sets.py`) | set membership and resolved bonuses |
| `exporters/export_class_stats.py` | `class-stats.json` | class stat contributions (main stat) |
| `exporters/export_disenchantments.py` | `disenchantments.json` | what an item yields when disenchanted |

### Recipes

| Exporter | Writes | Content |
|---|---|---|
| `exporters/export_recipes.py` | `recipes.json` | recipes with ingredients, results and profession |
| `exporters/export_recipe_sources.py` | `recipe-sources.json` | where a recipe can be obtained |

### Vendors and barter

| Exporter | Writes | Content |
|---|---|---|
| `exporters/export_vendor_items.py` | `vendor-items.json` | vendor stock |
| `exporters/export_barter.py` | `barter-raw.json` | barterers, their profiles and offers; a curve price keeps its table |

### World: positions, maps, landblocks

| Exporter | Writes | Content |
|---|---|---|
| `exporters/export_positions.py` | `positions.jsonl` | where every NPC, creature and object stands |
| `exporters/export_map_definitions.py` | `map-definitions.json` | the parchment-map tree, its frames and the map links |
| `exporters/export_landblocks.py` | `landblock-areas.json` | which area a landblock belongs to |
| `exporters/export_landblock_rooms.py` | `landblock-rooms.json` | the room of a landblock and of its cells |
| `exporters/export_map_markers.py` | `map-markers.json` | every marker the map layers, chest places and instance enemies use |
| `exporters/export_resource_markers.py` | `resource-markers.json` | where the client places resource nodes and crop fields |

`llb.catalogue.geo_areas` writes `geo-areas.json` from the area records; it has
no exporter of its own.

### Entities

| Exporter | Writes | Content |
|---|---|---|
| `exporters/export_classes.py` | `classes.json`, `class-enums.json` (via `catalogue/classes.py`) | the 12 classes and the derived armour/weapon/damage enums |
| `exporters/export_skills.py` | `skills.json` (via `catalogue/skills.py`) | skills, mounts, pets and travel skills |
| `exporters/export_mounts.py` | `mounts.json` (via `catalogue/mounts.py`) | the mount directory with one entry per collectible mount |
| `exporters/export_baubles.py` | `baubles.json` (via `catalogue/baubles.py`) | the bauble directory with one entry per panel bauble |
| `exporters/export_collections.py` | `collections.json` (via `catalogue/collections.py`) | the Collections panel's title sets |
| `exporters/export_skill_effects.py` | `skill-effects.json` | names of the effects a skill applies |
| `exporters/export_traits.py` | `traits.json`, `trait-trees.json` (via `catalogue/traits.py`) | traits, trait trees and their progressions |
| `exporters/export_effects.py` | `effects.json` (via `catalogue/effects.py`) | the effect records item sets and traits reference |
| `exporters/export_factions.py` | `factions.json` (via `catalogue/factions.py`) | reputation factions with their tier thresholds |
| `exporters/export_titles.py` | `titles.json` (via `catalogue/titles.py`) | titles with name, category and description |
| `exporters/export_mobs.py` | `mobs.json` (via `catalogue/mobs.py`) | creature records with classification and loot |
| `exporters/export_loot.py` | `loot-tables.json` (via `catalogue/loot.py`) | the ten loot record classes |
| `exporters/export_containers.py` | `containers.json` (via `catalogue/containers.py`) | containers, chests and their effects |
| `exporters/export_instance_loots.py` | `instance-loots.json` (via `catalogue/instance_loots.py`) | the instance lookup tables |
| `exporters/export_missions.py` | `missions-raw.json` | class-2651 mission templates |
| `exporters/export_encounters.py` | `encounters-raw.json` | all class-2651/1368 encounter templates with WorldJoin labels |
| `exporters/export_hobbies.py` | `hobbies-raw.json` | hobby records, profiles, territories, titles and items (including the 470 bird items) |
| `exporters/export_travels.py` | `travel.json` (via `catalogue/travel.py`) | travel nodes, routes and travel NPCs |
| `exporters/export_stats.py` | `stats.json` (via `catalogue/stats.py`) | property metadata behind the stat labels |
| `exporters/export_progressions.py` | `progressions.json` | the client's curves |
| `exporters/export_enums.py` | `enums/enum-names.json` | labels for the client's category enums |

`exporters/validate_export.py` writes no catalogue file; it reports accounting,
coordinate and reference checks for a run.

`exporters/export_sources.py --discover` walks the archive inventory and selects the
supported classes; it does not brute-force an ID range. `tools/dat_inventory.py`
records what the archives actually contain, so a run can be explained.

## Output

The JSON schema is described in [`docs/schema.md`](schema.md). Two rules
matter for anything built on top of it:

- `raw.jsonl` keeps the decoded properties as they are, one record per line. The
  normalised files are derived from it, so the Java backend can be replaced
  without changing the output format.
- A partial run is counted, never called complete: `errors.json` and
  `manifest.json` name what was skipped.

## Windows and other platforms

The reader runs on Windows: `os.pread` does not exist there (the archive falls
back to seek + read under a lock) and `os.open` needs `O_BINARY`, otherwise
0x1A ends a read. Both are handled in `llb/dat/archive.py`.

Written files use `\n`, never the platform's line ending, so a build on Windows
produces byte-identical output to one on macOS — the manifest hashes and the
published dataset depend on that.

Verified on 08.12.2026 with Wine 11.23 and the Windows embeddable Python 3.11
(`sys.platform == 'win32'`, no `os.pread`): the locale archive listed 318.059
entries and 286.762 string tables, table bytes hashed identical to the macOS
run, and `export_enums.py` produced a byte-identical file.

## Checks

The unit tests need no data — they build their own fixtures in a temporary
directory:

```sh
python3 -m unittest discover -s tests -p 'test_export_sources.py' -v
```

A smoke test against an installed client, four sample IDs, a few seconds:

```sh
python3 exporters/export_sources.py \
  --client "/path/to/LOTRO" \
  --ids tests/fixtures/sample-ids.txt \
  --languages de \
  --output ./out/smoke
```

Expect `counts.quests: 2`, `counts.deeds: 2`, `errors: 0`, `backend: "python-dat"`.
Verified on 06.12.2026 with a German client. A three-language full export writes
about 3 GB, so keep roughly twice that free: the export is staged before it is
moved into place.

## Python DAT reader (stage 1)

The archive layer now has a Java-free implementation. It reads the super block,
the directory tree, the block chain and the decompressed entries without a JVM:

```sh
python3 tools/dat_inventory.py --client "/path/to/LOTRO" > inventory.tsv
```

This is the inventory the Java tool used to write. Verified on 06.12.2026
against its output on the same client: 389,492 entries, byte-identical file,
3 seconds for both.

The property layer above it (quests, deeds, items) still runs through the Java
decoder; the reader is the first step of replacing it. Its unit tests build their
own archive, so they run without a client:

```sh
python3 -m unittest discover -s tests -p 'test_dat*.py' -v
```

## Python property decoder (stage 2)

A record's values are keyed by numeric property ids; the master property at
`0x34000000` maps them to names and types. Both are decoded in Python now:

```sh
python3 tools/dat_properties.py --client "/path/to/LOTRO" \
  --raw ../lotro-data/full-dat-en-de-fr-2026-11-03/raw.jsonl \
  --limit 200 --structure-only
```

The tool decodes the same records and compares them with the recorded Java
export. Verified on 06.12.2026: 26,435 of 26,476 records identical in structure.
The 41 that differ are game changes since the recording (a new region, an extra
quest objective, edited word counts), confirmed against a fresh Java run on the
same client.

Numbers are printed the way Java prints them: `Float.toString` rules, the
client's float32 map arithmetic, `BitSet` and `DatPosition` text.

## Python string layer (stage 3)

A string property carries no text. It points into a per-locale string table; the
format builder turns the reference into `${…}` markers and the renderer fills
them in. Both run in Python now, including the option tags (`${NAME:a[m]|b[f]}`)
and the variable names the client resolves by hash.

Verified on 06.12.2026 against a fresh Java run on the same client: 26,476 of
26,476 records **byte-identical**, every German, English and French text
included. `raw.jsonl` is fully reproducible in Python.

## Python source backend (stage 4)

`exporters/export_sources.py` no longer compiles or runs Java: records, properties and
texts come from `llb.dat`, and `--discover` uses the same Python
inventory the tool writes. The other exporters read their records through the
same backend: classes, effects, item metadata, item sets, items, progressions,
recipe sources, rewards, traits, travels and vendors.

No exporter compiles Java any more: the category enums and the stats table are
read in Python too.

Verified on 06.12.2026: the four sample IDs produce the same `raw.jsonl` as the
Java backend, byte for byte, and 1,000 records with three languages take about
three seconds.

## Python WState decoder (stage 5)

Two records are not property sets but object graphs: the class-2461 geo record
behind `locations.json`, and the trait control record that carries the virtue
map. `llb/dat/wstate.py` reads the class library at `0x56000000`
and the records themselves; `geo.py` decodes the geo payload.

Verified on 06.12.2026 against the Java backend on the same client: the geo
record is byte-identical (72 MB, 202,638 points) and the virtue map matches entry
for entry (1,217). `locations.json` and `exporters/export_traits.py` no longer need Java.

## Optional: the reference test

Nothing needs Java to export. One file stays as a reference:
`tests/reference/DatSourceReader.java`, the original decoder front-end. A single
test compiles it, reads ten records and compares them byte for byte with the
Python output, which is how a change in the client format gets proven instead of
guessed. The four jars it needs are described in
[`tests/reference/README.md`](../tests/reference/README.md); without them the test skips itself.


## Catalogue

The export feeds a neutral catalogue that the Magic Quest Log plugin and the
LOTRO Log Book website both consume:

```sh
python3 -m llb.catalogue --help
python3 -m llb.writers.lua_writer --help
```

The catalogue holds quests and deeds per language, the area tree, per-language
detail containers and one edge list per language. Field names are readable;
the client's short keys and its 1,000-entry detail blocks exist only in the Lua
writer. Consumers run the CLI (no import, no `sys.path`), so the plugin and the
website only exchange files.

Format, edge vocabulary and acceptance: [`docs/catalogue.schema.md`](catalogue.schema.md).
Epic chains, chapter stations and variants: [`docs/catalogue-epic.md`](catalogue-epic.md).
The generated relation model sits next to it: [`docs/erd.md`](erd.md), the file set and its producer table: [`docs/catalogue-files.md`](catalogue-files.md); the gap against LOTRO Companion's model is [`docs/relation-gap.md`](relation-gap.md).

## Tests

Two lanes, because the heavy tests open the client DAT archives and read LOTRO
Companion files (one streams four million map markers):

```sh
python3 tools/run_tests.py          # fast: 17 modules, ~1 minute
python3 tools/run_tests.py --all    # everything incl. the client runs, ~22 minutes
python3 tools/run_tests.py --list   # which module runs in which lane
```

A module counts as heavy when it imports the DAT reader, references the
Companion directory or spawns a subprocess. The fast lane covers format, edges,
the ERD, the file set and the fixture-based builders; run the full lane before a
release, not on every commit.

## Limits

- **Coverage is a selection, not the whole archive.** Supported quest, deed,
  geography, item, recipe, reward and landmark classes; other game content types
  are not decoded.
- **Each game patch can break the decoder.** The library has to be updated when
  the client format changes. That maintenance is the real cost of a tool like
  this.
- **The client is the source.** No client installation, no export; a test-server
  (Bullroarer) installation can be read the same way if you have one.
- **Game content is not licensed by this repository.** Quest and item texts
  belong to their rights holders. The code is Apache 2.0; see [`NOTICE`](../NOTICE).
- **Localisation is joined, not verified.** A translated string is what the
  language archive contains; it is not proof of independent review.

## Licence

Apache License 2.0. See [`LICENSE`](../LICENSE) and [`NOTICE`](../NOTICE).
