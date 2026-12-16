# The neutral catalogue file set

One build, one directory. `python3 -m llb.catalogue.all --output DIR` runs every
stage in dependency order and writes the manifest; nothing is assembled by hand.
Before this entry existed, stages wrote into `~/.cache/llb-catalogue` and
`lotro-data` as their own defaults chose, and a stale file could survive a run.

```sh
python3 -m llb.catalogue.all --output ~/.cache/llb-catalogue
python3 -m llb.catalogue.all --output /tmp/build --skip-catalogue
python3 -m llb.catalogue.all --output /tmp/build --only items,vendors
python3 -m llb.catalogue.all --data ../lotro-data --zeigen
```

The dated inputs (`full-dat-*`, `npcs-*`, `did-positions-*`, `placed-*`,
`rewards-*`, `rezepte-*`, `items-*`, `vendor-items-*`) are resolved to the newest
matching directory under `--data` (default `~/Developer/Lotro/lotro-data`, or
`MQL_DATA`), and the stages that pin a date receive that path explicitly. A
fresh export therefore needs no edit here; `--zeigen` prints every resolved
input, `--export` names the quest/deed export. `barter-raw.json`,
`travel-raw.json`, `mounts-raw.json`, `baubles-raw.json`, `milestones-raw.json`,
`npcs-raw.json`, `collections-raw.json`, `hobbies-raw.json` and
`allegiances-raw.json`, `reputation-modifiers-raw.json` and
`cosmetic-pets-raw.json`, `emotes-raw.json`, `dungeons-raw.json` and
`housing-raw.json` sit at the top of the data root and are passed the same way;
`missions-raw.json` from `exporters/export_missions.py`,
`encounters-raw.json` from `exporters/export_encounters.py` and
`relics-raw.json` from `exporters/export_relics.py` do too. The optional
`water-areas-raw.json` is produced by `exporters/export_water_areas.py` from
reviewed region 1 DAT and radar evidence; see [water areas](water-areas.md).

A full run takes about 2.5 minutes and writes 57 files (~916 MB), plus the
optional `water-areas.json` shard when its reviewed input is present. The raw
exports in `lotro-data` (`*-raw.json`, `inventory.tsv`, `positions.jsonl`) are
inputs, not part of the set, as are the DAT-derived tables `enums/enum-names.json`,
`map-definitions.json` and `geo-areas.json` that `exporters/` build once per
client update.

## Files

| File | Kind | Producer | Read by |
|---|---|---|---|
| `catalogue.json` | catalogue (schema 3, includes `epic_chains`/`epic_stations` and per-quest `epic`) | `llb.catalogue` (`llb.catalogue.epic`) | website `build_daten.py`, plugin Lua writer |
| `catalogue-details-<lang>.json` | catalogue details | `llb.catalogue` | website quest/deed pages, map shards |
| `edges-<lang>.json` | edges | `llb.catalogue` | ERD, data repo |
| `areas.json` | client geography / area tree mapping | `llb.catalogue.areas` | area pages/filters (planned), completeness checks |
| `items.json` | items | `llb.catalogue.items` | website item pages, vendor/barter joins |
| `item-edges.json` | edges | `llb.catalogue.items` | ERD, data repo |
| `item-stats.json` | item stats | `llb.catalogue.item_stats` | advisor values (`build_ratwerte.py`) |
| `item-sets.json` | item sets | `llb.catalogue.item_sets` | website set pages |
| `recipes.json` | recipes | `llb.catalogue.recipes` | website recipe pages |
| `recipe-edges.json` | edges | `llb.catalogue.recipes` | ERD, data repo |
| `vendors.json` | vendors | `llb.catalogue.vendors` | website vendor/barter pages |
| `vendor-edges.json` | edges | `llb.catalogue.vendors` | ERD, data repo |
| `containers.json` | containers | `llb.catalogue.containers` | instance chest pages |
| `container-edges.json` | edges | `llb.catalogue.containers` | ERD, data repo |
| `instances.json` | instances | `llb.catalogue.instances` | instance browser |
| `instance-edges.json` | edges | `llb.catalogue.instances` | ERD, data repo |
| `missions.json` | missions | `llb.catalogue.missions` | mission pages (planned) |
| `encounters.json` | encounter templates | `llb.catalogue.encounters` | encounter/instance pages (planned) |
| `birds.json` | birds | `llb.catalogue.birds` | birding and item pages (planned) |
| `warbands.json` | warbands | `llb.catalogue.warbands` | landscape warbands (planned) |
| `landmarks.json` | landmarks | `llb.catalogue.landmarks` | map shards, landmark pages |
| `milestones.json` | milestones | `llb.catalogue.milestones` | map app |
| `npcs.json` | npcs | `llb.catalogue.npcs` | quest pages, map app (planned) |
| `effects.json` | effects | `llb.catalogue.effects` | skills, traits |
| `skills.json` | skills | `llb.catalogue.skills` | class pages, traits |
| `traits.json` | traits | `llb.catalogue.traits` | class pages |
| `trait-trees.json` | trait trees | `llb.catalogue.traits` | class pages |
| `classes.json` | classes | `llb.catalogue.classes` | class pages, containers |
| `virtues.json` | virtues | `llb.catalogue.virtues` | `grants` targets |
| `titles.json` | titles | `llb.catalogue.titles` | title pages |
| `mounts.json` | mounts | `llb.catalogue.mounts` | mount pages (planned) |
| `tasks.json` | tasks | `llb.catalogue.tasks` | task pages (planned) |
| `baubles.json` | baubles | `llb.catalogue.baubles` | bauble pages (planned) |
| `collections.json` | collections | `llb.catalogue.collections` | collection pages (planned) |
| `hobbies.json` | hobbies and their find areas | `llb.catalogue.hobbies` | item pages, hobby pages |
| `allegiances.json` | allegiances with group, deeds and travel skill | `llb.catalogue.allegiances` | allegiance pages (planned) |
| `reputation-modifiers.json` | faction standing bonuses per tier | `llb.catalogue.reputation_modifiers` | faction pages (planned) |
| `cosmetic-pets.json` | cosmetic pets with companion and model | `llb.catalogue.cosmetic_pets` | pet pages (planned) |
| `emotes.json` | emotes with command, description, source, hidden/store flags | `llb.catalogue.emotes` | emote pages (planned) |
| `dungeons.json` | the client's interior areas | `llb.catalogue.dungeons` | dungeon list (planned) |
| `housing.json` | houses per homestead with type, flags and template plot/instance fields | `llb.catalogue.housing` | housing pages (planned) |
| `factions.json` | factions | `llb.catalogue.factions` | reputation pages, travel |
| `travel.json` | travel | `llb.catalogue.travel` | stable-master routes |
| `stats.json` | stats | `llb.catalogue.stats` | item values |
| `mobs.json` | mobs with placements, area names and target `quests`/`deeds` lists (added by `mob-targets`) | `llb.catalogue.mobs`, `llb.catalogue.mob_targets` | instance enemies, maps |
| `disenchantments.json` | disenchantments | `llb.catalogue.disenchantments` | item pages |
| `relics.json` | relics | `llb.catalogue.relics` | relic pages (planned) |
| `enums/enum-names.json` | enums | `exporters/export_enums.py` | every stage that names a client enum |
| `map-definitions.json` | maps | `exporters/export_map_definitions.py` | map app, landmarks, vendors |
| `geo-areas.json` | areas | `exporters/export_geo_areas.py` | place resolution |
| `water-areas.json` | water areas | `llb.catalogue.water_areas` | terrain atlas (planned) |
| `manifest.json` | manifest | `llb.catalogue.all` | the data repo, the checker |

The epic chain model (`llb/catalogue/epic.py`) is part of the `catalogue`
stage and writes the per-quest `epic` object plus `epic_chains` and
`epic_stations` into `catalogue.json`; see [`catalogue-epic.md`](catalogue-epic.md).

`npcs.json` is first written by the catalogue stage as a name-only projection of
`quest-giver-names.json` and then replaced by the NPC directory stage, which
keeps every one of those names.

`mobs.json` is first written by the `mobs` stage before `catalogue` (so the
edge projection can check creature targets). After `catalogue` the small
`mob-targets` stage reads `edges-en.json` and adds sorted `quests`/`deeds`
convenience lists to the targeted mobs; it does not re-evaluate objectives.

`areas.json` is built by the `areas` stage immediately after `catalogue` from
the export's `areas.json` and the finished `catalogue.json`. It keeps all 679
client area rows, maps each to its `area_tree` node (or explicitly marks it
hidden/duplicate) and checks the tree keys and `area_aliases` against
`catalogue.json`; it does not change `area_tree`.

`item-stats.json` is read from the data root (`item-stats.json`, one export
file, not a dated directory) and written beside the catalogue by
`llb.catalogue.item_stats`, which renames the export's two compact keys and
keeps its labels and manifest.

`enums/enum-names.json`, `map-definitions.json` and `geo-areas.json` come from
`exporters/` and are inputs to this build; they are not in the manifest, because
this run does not write them.

## What the build guarantees

- Stages run in dependency order (`effects` before `skills`, `skills` before
  `traits`, `items` before `vendors` and `containers`, `factions` before
  `travel`, `mobs` before `catalogue` before `areas` before `mob-targets`,
  `items`/`hobbies`/`catalogue` before `birds`, `catalogue` before
  `encounters`).
- Every stage reads the file of this build, not a default elsewhere: the
  orchestrator passes explicit `--items`, `--classes`, `--factions` paths.
- `manifest.json` names size, SHA-256, kind and count of every file, so a
  consumer can verify a download and the data repo can pin a build.
- A stale file cannot survive: the manifest lists what this run wrote, and a
  checker compares it against the directory.
- `tools/pack_dataset.py` packs a finished build into the data repository as one
  gzipped file per shard, with a manifest that names the group and both the
  packed and the unpacked hash. The result is published at
  [Sirhexalot/lotro-data-catalogue](https://github.com/Sirhexalot/lotro-data-catalogue).

## Still open

- Icons are not part of this set: the website still takes them from LOTRO
  Companion's `itemIcons.zip`.
