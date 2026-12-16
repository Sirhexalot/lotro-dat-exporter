# Catalogue schema (`catalogue.json`, schema 3)

Stage 2 of this repository: the DAT export (stage 1) becomes a neutral
catalogue that the plugin and the website both consume. The catalogue decides
content once; each consumer only formats its own artefact.

```
DAT  ->  export JSON  ->  catalogue (this schema)  ->  Lua writer / web reader
```

## Files

| File | Content |
|---|---|
| `catalogue.json` | core: quests and deeds per language, area tree, area aliases, area names, source hashes, counts |
| `catalogue-details-<lang>.json` | description, steps, targets, rewards, hunting hints per entry, one file per language |
| `edges-<lang>.json` | projection of the finished fields as edges |

The 1,000-entry detail blocks, the short Lua keys (`n`, `vl`, `v`) and `blk`
are **not** part of the schema: they are client-format concerns of the Lua
writer.

## Other neutral files

The catalogue layer is more than `catalogue.json`: every entity has its own
file, built by an exporter in `exporters/` and, where needed, a
`llb/catalogue/` module. The complete list of files, producers and readers is
[`catalogue-files.md`](catalogue-files.md); one command builds them all. The field-level source of every file is in
[`sources.md`](sources.md). By area:

- **Items:** `items.json`, `item-details.json`, `item-stats.json`,
  `items-meta.json`, `item-sets.json`, `class-stats.json`,
  `disenchantments.json`
- **Recipes:** `recipes.json`, `recipe-sources.json`
- **Vendors and barter:** `vendor-items.json`, `vendors.json`,
  `barter-raw.json`
- **World:** `positions.jsonl`, `map-definitions.json`, `geo-areas.json`,
  `landblock-areas.json`, `landblock-rooms.json`, `map-markers.json`,
  `resource-markers.json`, `areas.json` (published catalogue geography: all
  679 client area rows with ids, names, icons and status),
  [`water-areas.json`](water-areas.md) (reviewed region 1 water extents and
  unresolved candidates)
- **Entities:** `classes.json`, `class-enums.json`, `skills.json`,
  `skill-effects.json`, `traits.json`, `trait-trees.json`, `effects.json`,
  `factions.json`, `races.json`, `professions.json`, `titles.json`, `mobs.json`, `loot-tables.json`,
  `containers.json`, `instance-loots.json`, `travel.json`, `stats.json`,
  `progressions.json`, `enums/enum-names.json`
- **Containers:** `containers.json`, `container-edges.json`
- **Instances:** `instances.json`, `instance-edges.json`
- **Missions:** `missions.json` (class-2651 mission templates with level band, area and linked quest)
- **Encounter templates:** `encounters.json` (all 1,579 class-2651/1368 templates with kind, WorldJoin labels, quest references, duration, delving and hidden flags)
- **Birds:** `birds.json` (the 470 hobby birds with localized bird fields, Elvish name/gloss, quality, numeric bird type/call plus the client enum's `bird_type_label`, icons, hobby and area links)
- **Warbands:** `warbands.json` (one row per warband leader, grouped from its quest)
- **Relics:** `relics.json` (706 class-2219 relics with tier, item level, type, slots, stats, effects, sealed items and source tables)
- **Landmarks:** `landmarks.json` (name, targets, map pin, all placements, and the client's `MapNote_Discoverable` code/key where present)
- **Virtues:** `virtues.json` (20 records: id, name, trait details, the `grants` targets)
- **Mounts:** `mounts.json` (one entry per collectible mount, its size variants)
- **Tasks:** `tasks.json` (the task-board quests with hand-in item and faction)
- **Baubles:** `baubles.json` (one entry per panel bauble: fireworks, decorations)
- **Collections:** `collections.json` (the panel's title sets with pieces and races)
- **Quest metadata:** `quest-giver-names.json`, `deed-requirements.json`

`landmarks.json` publishes no boolean `discoverable` flag: `MapNote_Discoverable`
is the client enum 587202671 (`Discoverable_lm_*` identities), so the 2,473
landmarks with a nonzero code carry `map_note_discoverable` and
`map_note_discoverable_key`, while 0 (Invalid) and absent stay out.

The detailed sections below cover the core quest/deed catalogue and the
entities whose shape a consumer must know; the rest are field tables in
`sources.md`.

## Entry fields

Quests: `id`, `name`, `level`, `path` (`key`, `label`), `monster_play`,
`step_count`, `scaling`, `giver_position`, `next_quest`, `previous_quests`,
`repeatable`, `daily_reset`, `time_limit`, `fellowship`, `instance`,
`lotro_points`, `reputation` (`faction_id`, `tier`), `giver`,
`requires_quests`, `requires_any`, `min_level`, `requires_other`,
`requirements`, `session_play`, `mutually_exclusive`, `warband_candidate`,
`contains_instance_quest`, `can_bestow_inside_instance`, `show_raid_in_journal`,
`auto_share`, `pay_to_repeat_cost` (the positive numeric client cost only; the
client states no proven currency unit, so none is attached).
Explicit structure fields (language-neutral, stored separately from `path`):
`regions`, `zones`, `areas`, `place_sources`, `category_id`, `topic`, `class`,
`origin`, `event`, `world_event_ids`. See
[`catalogue-structure.md`](catalogue-structure.md) for the rules and sources.
Quest-only Boolean fields `shareable` and `raid` are present on quest records.
`shareable` is true by default and false only when `Quest_IsShareable` is
explicitly `0`; `raid` is true only when `Quest_IsRaidQuest` is `1`.

`warband_candidate` is a hint, not a membership: the English title prefix that
marks a warband entry (`Warband` for a quest, `Warbands` for a deed). The client
data has no warband object — no property, quest arc or map-note type names one —
so this field only says "the entry is called that in English" and never carries
a group id. The relations a warband page needs are the `targets` and `counts`
edges; an entry without a `counts` edge simply has no evidenced deed.

Deeds: the same core without quest-only fields, plus `replaced_by` and the
explicit structure fields `regions`, `zones`, `areas`, `place_sources`, `type`,
`class` (specific class deeds), `deed_filter`, `deed_tab`, `deed_group` and
`min_level` (client `Accomplishment_MinLevelToStart`). See
[`catalogue-structure.md`](catalogue-structure.md) and
[`lua-format.md`](lua-format.md) for the compact Lua keys.

Details: `description`, `steps` (`index`, `text`, `goals`: `text`,
`condition`, `count`), `targets` / `hunting_hints` / `quest_hints`
(`map_id`, `moormap`, `latitude`, `longitude`, `step`; targets also carry the
client location fields `objective_index`, `condition_index`, `target_id`,
`cell`, `block_x`, `block_y`, `local_x`, `local_y`, `local_z` where stated;
hunting hints also carry `did`, `territory`, `species`, `source`), `monsters` and `completes`
(`[objective index, id]` rows that the `targets` and `counts` edges are built
from), `rewards` (`kind`, `name`, `quality`,
`level`, `count`, `bound`, `item_id`).

Positions keep the key order of the game data; the Lua writer depends on it for
byte-identical output.

## Hidden content

Test and developer entries stay in the data:

| `hidden_reason` | Rule |
|---|---|
| `filtered` | `overrides.json` → `hidden_ids`, or category `Test` / `Level Up` |
| `placeholder` | title contains `DNT` or `HIDING CONTENT` |
| `zone` | zone in `HIDDEN_ZONES` or area name in `HIDDEN_AREA_WORDS` |
| `test` | mission/encounter template name or description carries a test marker (`DNT`, `TBD`, `TEST`, `Test`, `PVMP_TEST`, `Quest Test`) |
| `prototype` | encounter template name carries `Prototype` |
| `test` / `placeholder` (areas) | client area name is a test area (`Test`, `Mount Test Area`, `Skirmish-ville`, `Eyes and Guard Tavern`, `Seamia East/West`) or a placeholder (`Unexplored Territory`, `NAME_ME - ...`, `TBD - ...`, `the shadows...`); see `areas.json` and hidden client nodes in `area_tree` |

Writers drop these entries. Counts in the manifest cover visible entries only.
`missions.json` and `encounters.json` also inherit the hidden reason of their
linked quest from `catalogue.json`; that reason wins over the template's own
test marker.

## Enum labels

`enums/enum-names.json` is read from the client's enum tables (QuestCategory,
AccomplishmentUITab, MapNoteType) with `export_enums.py`; it is the first
reference table and the proof that labels can come from the DAT. See
[`sources.md`](sources.md).

## Items

`items.json` is the neutral item object, written from the client item export:

```sh
python3 -m llb.catalogue.items \
  --source ~/Developer/Lotro/lotro-data/items-2026-11-08/items.json \
  --output ~/.cache/llb-catalogue
```

It holds one record per item id with readable fields: `name` and `description`
per language, `quality`, `item_level`, `min_level`, `category`, `slot`,
`armour_type`, `weapon_type`, `damage_type`, `icon`, `armour`, `dps`,
`max_damage`, `weapon_speed`, `bind_mode`, `unique`, `scalable`, `stats`,
`set_id`, `scaling_min_level`, `scaling_max_level`, `required_class`,
`required_profession`, `essence_slots`, `max_level`. The full field table with
its source is [`sources.md`](sources.md); the round trip is lossless
(`tests/test_items.py`).

`item-edges.json` carries the edges the item export evidences itself:
`requires_level` (`ml`), `requires_class` (`rc`), `member_of` (`set`) and
`same_as` (name, category, slot) — 253,622 edges, one direction, ids only.
`same_as` points every member of a group at the group's lowest id; the groups
are derived transitively. `member_of` is the set membership;
`part_of` stays reserved for instance → cluster. `sold_by` and `bartered_for`
live in `vendor-edges.json` (194,900 edges), `grants` in
`edges-<language>.json`. `dropped_in` is written to `container-edges.json`;
its resolved chance and applicable classes are recorded in `containers.json`.

## Containers

`containers.json` holds one record per chest: `id`, localized `name`, `tier`,
`tier_plus`, and resolved loot `rows` (`item`, `chance`, `classes`). Class
specific probabilities are kept with the container loot data; the edge file
contains one `dropped_in` edge per unique container/item pair.

## Instances

Build the instance finder records from the raw client export:

```sh
python3 -m llb.catalogue.instances \
  --source ../lotro-data/instance-finder.json \
  --output ~/.cache/llb-catalogue
```

`instances.json` stores each finder entry's id, localized name, `cluster_id`
(the encounter category as text), localized cluster/type/group labels, picker,
group sizes, maximum players, `[minimum, maximum]` levels and difficulties.
`instance-edges.json` writes the corresponding `part_of` relation from instance
to cluster. Finder record and enum sources are documented in
[`sources.md`](sources.md).

## Missions

Build the mission records from the raw client export:

```sh
python3 -m llb.catalogue.missions \
  --source ../lotro-data/missions-raw.json \
  --export ../lotro-data/full-dat-en-de-fr-2026-12-09 \
  --catalogue ~/.cache/llb-catalogue/catalogue.json \
  --output ~/.cache/llb-catalogue/missions.json
```

`missions.json` holds 415 missions keyed by client id: localized name and
description, the linked `quest`, the quest's `path` keys, the resolved `area`
(zone key and labels, present for 303), the scaling `levels` band, group sizes,
maximum players, difficulty tiers, `delving_eligible`, `requires` (level gate,
faction, quests, classes), `repeatable`/`max_times`, `daily_reset` and the
resolved monster `loot` rows. Mission records carry no giver, duration or
completion reward; those keys are absent, not empty placeholders. The class
split and the field sources are documented in [`sources.md`](sources.md).

## Encounter templates

Build the complete encounter template entity from the raw client export:

```sh
python3 -m llb.catalogue.encounters \
  --source ../lotro-data/encounters-raw.json \
  --catalogue ~/.cache/llb-catalogue/catalogue.json \
  --output ~/.cache/llb-catalogue/encounters.json
```

`encounters.json` holds all 1,579 client records of classes 2651 and 1368,
keyed by client id. It does not replace `instances.json` (the 167 finder
entries selected by `WorldJoinControl`) or `missions.json` (the 415 class-2651
mission records); both are contained unchanged. Each record carries `id`,
`class_index`, `kind` (`mission` 415, `finder_instance` 173, `prototype` 1,
`private_instance` 990), localized `name` and `description`, and every client
field present: `encounter_type`; `type`/`type_label` and
`cluster_id`/`cluster` from the WorldJoin enum tables; `group_sizes`,
`max_players`, `levels` (`[min, max]`) and `difficulty_tiers`; linked quest ids
`quest`, `quests`, `featured_instance` (`cap_quest`/`non_cap_quest`),
`associated_quests`, `random_bestowal_quests` (`count`/`quests`) and
`epic_quest` (`quest`/`objective`); `duration_minutes` (positive only);
`delving_eligible`; `content_layer`, `milestone`, `public_instance`; and
`hidden`/`hidden_reason` for test, prototype and hidden-quest templates. A field
the client omits is absent. The exact counts, label sources and hidden rules
are in [`sources.md`](sources.md).

## Birds

Build the bird entity from the raw hobby export:

```sh
python3 -m llb.catalogue.birds \
  --source ../lotro-data/hobbies-raw.json \
  --items ~/.cache/llb-catalogue/items.json \
  --hobbies ~/.cache/llb-catalogue/hobbies.json \
  --catalogue ~/.cache/llb-catalogue/catalogue.json \
  --enums ../lotro-data/enums/enum-names.json \
  --output ~/.cache/llb-catalogue/birds.json
```

`birds.json` holds the 470 birds keyed by their class-796 client id (the same
key as `items.json`): `id`, `item_id`, cleaned localized `name`, the raw
localized `description` block with real line breaks, parsed localized `class`,
`subclass`, `type`, `found_in` and `habitats` (the client's Description labels,
including the German and French spelling variants), `elvish_name` and
`elvish_gloss` split per language, `quality` (`code`, item key such as
`COMMON`, and localized `ItemQuality` enum `label`), numeric `bird_type` with
its exact client enum identifier `bird_type_label` (`HobbyBirdType`, 587203737;
literal text, not localized), numeric `bird_call` (a sound Data File ID with no
name table), `icon`, `icon_large`, `icon_background`, relation fields `hobby`
(`birding`) and `hobby_id` (`7006B1F4`), and `areas` from the hobby profiles
(`area_id`, localized `names`, `min_proficiency`, `max_proficiency`, `weight`,
`catalogue_area` and the matching `area_key` in `area_tree`). All 470 ids
exist in `items.json`; all 470 have a three-language name, an Elvish name, a
bird type/call, quality, icons, a hobby and at least one area (576 area links,
all matched to a catalogue area key). The parsing rules and label sources are
in [`sources.md`](sources.md).

## Warbands

`warbands.json` holds one row per warband leader creature, keyed by the
creature's client record id. The client has no warband object; the row is built
from the warband quest's kill objective (`QuestEvent_MonsterDID`) and carries
`name` (leader, DE/EN/FR), `title` (the quest's own "Warband: <name>"),
`description`, `level`, `path`/`area`, `places`, `quests`, `deeds`, `group`,
`repeatable`/`daily_reset`/`retry_seconds`, `min_level`/`mutually_exclusive`,
`reputation` and `loot`. 84 rows over 97 quests; a field the client does not
state is absent. The evidence and the fill numbers are in
[`sources.md`](sources.md).

## Relics

The legendary relics are client class 2219 and not items: no record is in
`items.json`, and none carries an item property (quality, category, slot, bind
mode, stack size). `relics.json` holds the 706 records keyed by client id:

```sh
python3 -m llb.catalogue.relics \
  --source ../lotro-data/relics-raw.json \
  --containers ../lotro-data/containers-raw.json \
  --loot-tables ../lotro-data/loot-tables.json \
  --items ~/.cache/llb-catalogue/items.json \
  --stats ~/.cache/llb-catalogue/stats.json \
  --progressions ../lotro-data/progressions.json \
  --effects ~/.cache/llb-catalogue/effects.json \
  --classes ~/.cache/llb-catalogue/classes.json \
  --output ~/.cache/llb-catalogue/relics.json
```

Each row carries `name` (DE/EN/FR), `tier`, `item_level` (the level the stat
curves are evaluated at), `required_item_level`/`min_level`, `type`/`types`,
`container_slots`/`slots`, `group`, `required_classes`, `stats`/`extra_stats`
(stat ids resolved through `stats.json`), `effects`, `sealed_items` (the items
whose `ItemAdvancement_RunicToCreate` names the relic), `relic_lists`,
`treasure_groups`, `refund` (the heritage runes of its trophy list),
`deconstruction_value` and `icon`. A field the client does not state is absent;
the evidence is in [`relics.md`](relics.md) and [`sources.md`](sources.md).

## Recipes

`recipes.json` is the neutral recipe file: `id`, `result` and
`critical_result` (`[item id, quantity]`), `profession`, `tier`, `category`,
`critical_chance`, `duration`, `cooldown` (seconds from the client's
`CooldownControl` duration map, when stated), `xp`, `guild`, `one_time`,
`facility` (localized), `ingredients`, `optional_ingredients`, plus the
profession/tier/category label maps and the item labels the recipes use.
`recipe-edges.json` adds `result` and `ingredient` edges (41,488). Field table:
[`sources.md`](sources.md).

## Vendors

`vendors.json` is the neutral vendor object (2,293 entries): 1,199 vendors,
269 vendors that also barter and 825 pure barterers.

```sh
python3 -m llb.catalogue.vendors --output ~/.cache/llb-catalogue
```

One record per vendor id with readable fields:

- `id`, `name` (DE/EN/FR), `type` (`vendor` / `both` / `barter`), `title`
  (DE/EN/FR, empty where the client names no occupation), `barters` (only for a
  vendor that appears in the barter source).
- `places`: the recorded positions with the landblock that resolves them.
  `region`, `latitude`, `longitude`, `block` (`[region, blockX, blockY, cell]`),
  `map_id`, and where evidenced `place` (DE/EN/FR), `chain` (`id`, `tier`,
  `name`, `map_id`, `map_tier`) and `room_picture` with `pin` (`x`, `y` in
  percent). An unnameable place ("Unexplored Territory") stays without `place`;
  a room has `map_id: null` and no `region`, because the client's landblock says
  "inside".
- `stock`: the item ids the vendor sells, as far as the item catalogue names
  them.

The barter relation is a section of its own, because a barterer can exist
without a vendor entry and its offers are needed on item pages:

```json
"barter": {
  "source": "client",
  "vendors": {"<vendor id>": ["<profile id>", "..."]},
  "profiles": {"<profile id>": {
    "name": {"de": "...", "en": "...", "fr": "..."},
    "offers": [{"give": [[id, qty]], "receive": [[id, qty]]}]
  }},
  "names": {"<item id>": {"de": "...", "en": "...", "fr": "..."}}
}
```

`vendors` holds every barterer of the client export, in file order (a repeated
profile reference stays repeated), including one without a page. `profiles`
carries the localized name and the offers in definition order, with the goods
exactly as stated - an item the item catalogue does not name stays in the offer.
A consumer filters the offers to the items it can show and sorts them; the
source order is the tie-breaker.

A price that scales with a level has no single quantity: it is
`[item, null, table]`, and the page says "price rises with level" instead of
showing a number that is wrong for most players. A fixed price stays
`[item, quantity]`. The offers are built inside the package from the client
export (`barter.py`, `build_from_export`); `barters.xml` is only the parity
fallback. The full field table with its source is [`sources.md`](sources.md).

`requires` states what the list needs before it opens, as the client's
`DefaultPermissionBlobStruct` on the profile (class 1943) says it - the same
for every offer of that list, never an attribute of one offer:

```json
"requires": {
  "faction": {"id": "<faction id>", "tier": 4},
  "min_level": 71,
  "events": [{"text": {"de": "...", "en": "...", "fr": "..."},
              "world_event": "<world event id>", "operator": 1, "value": 65}],
  "quests": [["<quest id>", 1, 1]],
  "classes": [162],
  "monster_player": true
}
```

Every key is optional and appears only where the record carries it; a list
without a stated requirement has `{}`. `faction.tier` is the reputation tier
of `factions.json` (1..n per faction, labels from the client). `events` is
the `Usage_WorldEvent_AllConditionList`: the player-facing sentence mostly,
with the world-event reference and its operator where the record has one. 47
profiles reference a world event whose record carries only a developer note
("DNT - ..."); those keep the reference and no text. `quests` stay raw
`[quest, status, operator]`, `classes` are class ids and `monster_player` is
the client's PvMP gate. A condition entry with neither text nor a world-event
reference states nothing and is not stored.

`places.py` is the place resolution: landblock → area/room, the chain above it
and the room picture with its pin. It keeps the behaviour of the website's
`tools/zonen.py`; the catalogue's map list and the interior crop boxes are
parameters, because that geometry is not part of the neutral layer yet.

## Area tree and schema 2 migration

`area_tree` holds the visible tree (`region:Eriador`, `zone:The Shire`,
`area:The Shire:Bree`) with labels in DE/EN/FR and a parent key. Schema 2
(2026-12-15) completes the third level from the client's own 679 class-690
area rows while keeping the visible order of 8 regions and 78 zones:

- 8 regions, 78 zones, 638 area nodes (602 visible client areas, 8 hidden
  test/placeholder client nodes, 28 existing special category names). The
  previous tree had 569 area nodes; 21 legacy keys are gone and listed in
  `area_aliases` (13 old multiple assignments/category placements plus 8
  spelling variants: `Wilermore:Fallows`, `Beorning-lands`, `Rath Dúath` and
  five Umbar-môkh names with "The" capitalisation). Every old key maps to a
  canonical key in the new tree.
- Client areas named exactly like their own zone (`Agarnaith`, `Eastfold`,
  `Elderslade`, `Erebor`, `Lhingris`, `Lossarnach`, `Ringló Vale`,
  `Sûg Nidar, the Fearwater`, `Westfold`) merge into the zone node instead of
  duplicating the name. That zone node carries `client_ids` and `icon`. The 13
  merged client rows map to 9 zones (4 duplicate rows merge into the canonical
  row).
- Client area nodes carry optional `client_ids` (sorted 8-digit uppercase hex
  client area IDs; one node per zone and English name, duplicates listed in
  the same array) and `icon` (nonzero client `Area_Icon`). Hidden client rows
  carry `hidden: true` and `hidden_reason` (`test` or `placeholder`).
  Unmapped hidden rows (Seven placeholder/test rows in Hithaeglir and Seamia)
  stay only in `areas.json`.
- `area_names` still maps English client area names to their three languages;
  labels and names are trimmed.
- `area_aliases` maps every removed legacy area key to its canonical key.
  Consumers that persisted area keys must resolve through it (or migrate to
  the new keys). Quest/deed `path`, `regions`/`zones`/`areas`,
  `place_sources` and `located_in` edges in the fresh build already use the
  canonical keys. 527 quests and 12 deeds changed their geographic place
  (moved to the client territory's zone, or to the client's
  "(King's Gondor)" area); thematic branches (`theme:festival`, `theme:epic`,
  instances, missions, class, origin, craft, other) are unchanged.
- `areas.json` is a new catalogue entity (schema 1) with `kind: "areas"`:
  `regions`, `territories`, `areas` maps keyed by 8-digit uppercase client ID,
  localized `name` DE/EN/FR, `territory`, `region`, `icon`, `zone`,
  `tree_key`, `status` (`assigned`, `duplicate`, `hidden`), `duplicate_of` on
  duplicate rows, `merged_into` on self-zone rows, and `hidden`/
  `hidden_reason` (`test`/`placeholder`). `counts` records 5 regions, 86
  territories (82 names), 679 areas (606 names, 52 duplicate names over 73
  extra rows), 611 assigned rows (602 to area nodes, 9 to zone nodes), 53
  duplicate rows (49 to areas, 4 to zones), 15 hidden rows (6 test, 9
  placeholder; 8 in area_tree, 7 unmapped). Canonical client ID is the lowest
  8-digit hex ID in a duplicate group; its icon is the node icon.
- Schema compatibility: `catalogue.json` (and details/edges schema value) is
  now **schema 2**; readers must accept schema 2. `builder_schema` is 4. All
  other fields are additive; the only removals are the 21 aliased area keys.
  `catalogue.json` `area_tree` entries gain optional fields (`client_ids`,
  `icon`, `hidden`, `hidden_reason`); `area_aliases` is new. `areas.json` is
  new with its own schema 1. The raw `geo-areas.json` input is unchanged.

## Epic story model and schema 3 migration

Schema 3 (2026-12-15) adds the derived epic story chain model to
`catalogue.json` and to every quest record. Raw quest fields, progress and
existing keys are unchanged; the addition is purely additive:

- every epic quest record gains an `epic` object: `chain`, `chain_order`,
  optional `start`, `book`, `book_order`, `book_kind`, `role`, optional
  `side_kind`, optional `station`, `chapter`, `order`, `counts_progress`,
  optional `variants` (other quest ids of the same chapter station) and
  optional `implies` (transitively earlier station ids of the same linear
  chain). Side content has `role: "side"` and no station fields.
- `catalogue.json` gains top-level `epic_chains` (10 chains with their books
  and station id lists) and `epic_stations` (908 stations with members,
  implies and progress flag).
- `Quests_<lang>.lua` carries the same fields in a nested `ep` table with short
  keys (`QuestDetails_<lang>.lua` stays unchanged) (`c`, `co`, `st`, `b`, `bo`, `bk`, `r`,
  `sk`, `s`, `ch`, `o`, `cp`, `v`, `i`).
- 1,554 epic quests (1,551 visible, 3 hidden placeholders), 908 stations;
  10 chains (Vol. I–V, Before the Shadow as starting epic, four story arcs).
- A station is one chapter unit: any completed member (including an instance
  part or a class/race/solo/group variant) fulfils the station. `implies` is
  derived from the client quest graph, not only chapter numbers, so parallel
  branches (Vol. I Book 3 4–6), off-spine chapters (Black Book 3.2/3.3) and
  the unnumbered Halros choice between Vol. III Book 1 chapters 4 and 5 do not
  produce false mandatory edges. `pq` is never used as a prerequisite list.

Readers must accept schema 3; `builder_schema` stays 4. Details and edges
files also carry the schema value 3; their records are unchanged (the new
fields live only in `catalogue.json` and the generated Lua). The contract,
field table, Lua mapping and consumer recipe are in
[`catalogue-epic.md`](catalogue-epic.md).

## Edges

Closed vocabulary and entity directory: `llb/catalogue/edges.py`.

`prerequisite`, `reward`, `grants`, `bestowed_by`, `follows`, `ingredient`, `result`, `member_of`,
`sold_by`, `bartered_for`, `dropped_in`, `detects`, `located_in`, `part_of`,
`same_as`, `requires_class`, `requires_level`, `requires`, `targets`, `counts`.

One direction only; the inverse is derived. Every edge names its `source`
field. Twenty kinds are emitted. These stages
write their respective edge files:

| kind | from | to | source | attributes |
|---|---|---|---|---|
| `prerequisite` | quest, deed | quest, deed | `v` / `vo` | `operator`: `and` / `or` |
| `reward` | quest, deed | item | `rw` | `quantity`, `selectable` |
| `grants` | quest, deed | title, virtue, trait, emote | `rw` | — |
| `bestowed_by` | quest, deed | npc | `Quest_RoleArray` / `Quest_BestowalRoles` | — |
| `follows` | quest | quest | `nq` (`Quest_NextQuest`) | — |
| `detects` | quest, deed | landmark | `s` | `condition` |
| `located_in` | quest, deed | area | `p` | `level`: `region` / `zone` / `area` |
| `targets` | quest, deed | mob | `Quest_CompletionConditionArray/QuestEvent_MonsterDID` | `objective` |
| `counts` | deed | quest, deed | `Quest_CompletionConditionArray/QuestEvent_QuestComplete` | `objective` |
| `requires` | quest, deed | race, faction, profession, trait, effect, rank, level, world_event | `DefaultPermissionBlobStruct` | `kind`; optional `operator`, `tier`, `proficiency`, `conditions` |

The item, recipe and vendor stages write `item-edges.json`,
`recipe-edges.json` and `vendor-edges.json`. One edge per (`from`, `to`,
`kind`); repeated rewards sum `quantity`. A granted title, virtue, trait or
emote keeps its client id as `reward_id` in the detail file, which is what the
edge points at.

`requires` is built from the `DefaultPermissionBlobStruct` of quests and deeds.
Its `kind` distinguishes `race`, `faction`, `profession`, `trait`, `effect`,
`glory_rank`, `level_cap` and `world_event`. Trait and world-event alternatives
carry `operator: and|or` (an array if the same target appears in both lists);
faction requirements may carry `tier`, craft requirements may carry
`proficiency`, and world-event edges carry the number of
conditions for that event. Race IDs resolve through the client race records;
profession IDs use the labels in `recipes.json`. World-event targets are
external IDs without a name file. `requires_other` remains as a compatibility
Boolean, derived from non-quest permission conditions, including any represented
by `requires` edges. The client permission blob has no difficulty condition, so
no difficulty requirement is inferred.

The comparison with LOTRO Companion's model — which relations it has that we do
not emit, and which are ours alone — is in [`relation-gap.md`](relation-gap.md).

Quests and deeds share one id space, so a prerequisite edge names its target
type from the target's own record, never from the source. A target that points
at an id the catalogue does not hold is not written as an edge; the id is
listed once in the file's `unresolved` array (today 26 ids: a prerequisite
quest, counted entries and creatures the mob table lacks).

`targets` and `counts` come from the objectives, not from a title or a name:
`targets` is a creature the entry names (`QuestEvent_MonsterDID`) and is
emitted for every event kind that carries one, not only the defeat event.
`counts` is a quest or deed the entry wants completed
(`QuestEvent_QuestComplete`), so it says "this deed is advanced by that entry"
and is never read as a prerequisite. Both keep the objective index as
`objective`, are deduplicated per pair (the first objective that names the
target wins), and are written for visible entries only. Their targets resolve
the same way as a prerequisite: a counted id in neither set, or a creature the
`mobs.json` stage does not hold, goes to `unresolved` instead of a dangling
edge.

The `mob` entity is new here: `mobs.json` has carried the creature records all
along, but no edge kind pointed at them before. A consumer that shows a creature
name reads it from `mobs.json` by id; the edge itself carries no name. For
convenience `mobs.json` also carries sorted `quests` and `deeds` id lists on
the targeted mobs; `mob-targets` derives them from the `targets` edges after the
catalogue stage, so the edges stay the single source (with objective index) and
no target rule is duplicated.

## CLI

```sh
# catalogue + Lua (plugin build)
cd lotro-dat-exporter
python3 -m llb.catalogue \
  --export ../lotro-data/full-dat-en-de-fr-2026-11-03 \
  --enums ../lotro-data/enums/enum-names.json \
  --lore "/path/to/LOTRO Companion/app/data/lore" \
  --moormap ../lotro-data/moormap/Defaults.lua \
  --landblocks "/path/.../landblocks.xml" \
  --npcs ../lotro-data/npcs-2026-11-03 \
  --did-positions ../lotro-data/did-positions-2026-11-03/positions.jsonl \
  --placed-entities ../lotro-data/placed-2026-11-03/raw.jsonl \
  --rewards ../lotro-data/rewards-2026-11-06/rewards.json \
  --catalogue ~/.cache/llb-catalogue \
  --output ../MagicQuestLog/plugin/MagicQuestLog/Data

# catalogue only (website)
python3 -m llb.catalogue ... --no-lua --catalogue ~/.cache/llb-catalogue

# Lua from an existing catalogue
python3 -m llb.writers.lua_writer \
  --catalogue ~/.cache/llb-catalogue --output ../MagicQuestLog/plugin/MagicQuestLog/Data
```

Consumers run the CLI; they do not import the package. A consumer that knows the
repository path runs the module with that directory as working directory.

## Acceptance

- `Quests_*.lua`, `Deeds_*.lua`, `QuestDetails_*.lua`, `manifest.json`:
  byte-identical to the frozen reference.
- `web/daten-<lang>.js`, `web/daten-taten-<lang>.js`: identical in DE/EN/FR.
- `MagicQuestLog/tools/compare_catalogue.py`: no field differences.

## Diagram

[`erd.md`](erd.md) is generated by `tools/build_erd.py` from the vocabulary and
a built catalogue: Mermaid `erDiagram` at type level, the edge count as label,
the entity directory as a table. `tests/test_erd.py` fails when the document is
stale. Cardinalities are measured from edge degrees in the current build, not
declared; optionality reflects whether every observed source or target has an
edge. Edge kinds without an exporter stage are listed below the diagram under
"Not emitted yet", not drawn.
