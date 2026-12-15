# Explicit structure fields for deeds and quests

`catalogue.json` keeps its linear `path` unchanged. Alongside it, the
`deeds[locale]` and `quests[locale]` entries carry explicit, language-neutral
fields for place, kind and client-side classification. Display names stay in
the catalogue's existing localized places: `area_tree` labels for area keys,
`enum-names.json` for category labels, and the localized `name` / `path` parts.
The new fields are identical in the EN, DE and FR lists; only `name`, `path`
labels and the other already-localized fields differ between locales.

The implementation is `llb/catalogue/structure.py`; the explicit reference
tables (deed types/filters, quest category events/aliases, mob divisions,
festival world-event names) are in `llb/catalogue/structure_tables.json`.
Build order and input handling are documented in
[`catalogue-files.md`](catalogue-files.md); field-source notes are in
[`sources.md`](sources.md).

## Deeds

| Field | Type | Meaning and source |
|---|---|---|
| `regions` | `string[]` | `region:<Region>` keys from `area_tree`, derived from the zone keys. Empty when no zone is evidenced. |
| `zones` | `string[]` | `zone:<Zone>` keys from `area_tree`. Sorted, unique. |
| `areas` | `string[]` | `area:<Zone>:<Area>` keys from `area_tree`. Sorted, unique. Sources that name a sub-area (geo area IDs, quest categories, position landblocks, referenced quests/deeds, path) add keys; no synthetic sub-area is invented. |
| `place_sources` | `string[]` | Provenance of the place fields, sorted, unique. Codes: `monster_division:<code>`, `geo_area:<id>`, `quest_category:<code>`, `quest_ref:<id>`, `deed_ref:<id>`, `locations:<area-id>`, `did_position:<did>`, `path:<key>`. |
| `type` | string | `slayer`, `reputation`, `class`, `explorer`, `lore`, `event`, `race` from `properties.Accomplishment_Category` through the 19-code table of Companion `DeedsLoader.handleDeedType` (codes 2/3/5/6/26/28/30/35/36/38/40/41 are class deeds; 22 is generic class). |
| `class` | string, optional | Class key for specific class codes: `Captain`, `Guardian`, `Minstrel`, `Burglar`, `Hunter`, `Champion`, `Lore-master`, `Warden`, `Rune-keeper`, `Beorning`, `Brawler`, `Mariner`. Absent for the 8 generic class deeds (`Accomplishment_Category = 22`) and non-class deeds. |
| `deed_filter` | string, optional | `properties.Accomplishment_UIFilter` 1–4 -> `explorer`, `reputation`, `lore`, `slayer` (client enum 587202826 labels). Absent for 643 visible deeds without a filter. |
| `deed_tab` | integer | `properties.Accomplishment_UITab` (client enum 587202588 `AccomplishmentUITab`; 79 tabs used by visible deeds). |
| `deed_group` | integer, optional | Group of the tab from client record `70008CDB` in the export's `raw.jsonl` (`Accomplishment_DeedUIGroups_Array`), 10 groups. Absent only if the input lacks that record or a tab's group. |
| `min_level` | integer | Client `properties.Accomplishment_MinLevelToStart`: the deed's minimum level to start (all 5,536 deed records of the 09.12.2026 client carry it; range 1–160). Independent of `level` (`Quest_ChallengeLevel`); 3,217 of 5,536 deeds differ between the two. Not taken from Red Book. |

### Deed place rule

For a deed whose existing path has a geographic zone (a region path), the
explicit place is that path place, with `place_sources` naming the client
evidence or `path:<key>` when the existing path fallback is the only available
source. For the 2,930 category deeds whose path has no zone place, the record
fields are read in this evidence set, with union and ambiguity preserved:

1. `properties/objectives` completion events:
   - `QuestEvent_MonsterGenus_Array[].Quest_MonsterDivision` -> enum 587202657
     `MobDivision` name -> zone (the prefix rules from the research report are
     materialised in `structure_tables.json`; 304 named divisions map to zones,
     all others stay empty).
   - `QuestEvent_TerritoryDID` and
     `QuestEvent_MonsterGenus_Array[].Quest_MonsterRegion` -> client area record
     (`areas.json`, `Area_Name`/`Area_Territory`) -> zone; placeholder names
     (`Unexplored Territory`, `Unassigned`, `Seamia`, `unknown`, ...) are dropped.
   - `QuestEvent_QuestCompleteCategory` -> `QuestCategory` English label through
     the existing `place` / map-place resolution and the `Mûr Ghala: X` /
     `Draugardh: X` suffix-zone rule.
   - `QuestEvent_QuestComplete` -> a quest's existing path zone/area
     (`quest_ref:<id>`), or another deed's evidence through a fixed point over
     the deed completion graph (`deed_ref:<id>`).
   - `QuestEvent_LandmarkDID`, `QuestEvent_MonsterDID`, `QuestEvent_ItemDID`,
     `QuestEvent_NPCTalk` -> positions.jsonl cell `00000000` block ->
     `landblock-areas.json` -> zone/area.
2. `locations.json` rows of the deed id -> landblock -> zone/area.
3. For a region-path deed, the existing path's zone as documented above.

Every value is unioned over all sources; several zones/areas are kept in the
sorted arrays rather than picking one. No category/tab label is turned into a
landscape. A source that names no area or zone contributes nothing.

### Deed gaps

Across the 2,930 category deeds (all, including 5 hidden): 651 have exactly one
zone, 90 have several evidenced zones, and 2,189 have none. Visible (2,925):
651 / 89 / 2,185. The 49 Delvings under tab 71 (`Swanfleet & Cardolan`) stay
without a zone: Delving is a global system, not a landscape. The remaining gaps
are instance/event/meta deeds and the documented regional-tab gaps (e.g.
Southern Mirkwood's `The Siege of Mirkwood`). They remain empty by design.

## Quests

| Field | Type | Meaning and source |
|---|---|---|
| `regions` | `string[]` | `region:<Region>` keys from `area_tree`, derived from `zones`. |
| `zones` | `string[]` | `zone:<Zone>` keys from `area_tree`; sorted, unique. A regional path's place is kept unchanged; theme paths receive zones only from evidenced category aliases, instance clusters, positions or a fallback path place. |
| `areas` | `string[]` | `area:<Zone>:<Area>` keys from `area_tree`; sorted, unique. |
| `place_sources` | `string[]` | Codes: `quest_category:<code>`, `quest_category_alias:<English label>`, `instance_cluster:<cluster-id>`, `did_position:<NPC id>`, `locations:<area-id>`, `path:<key>`. |
| `category_id` | integer | Raw `properties.Quest_Category` (client enum 587202585 `QuestCategory`). |
| `topic` | string | `regional`, `epic`, `instance`, `mission`, `event`, `class`, `origin`, `craft`, `task`, `delving`, `allegiance`, `neighbour`, `housing`, `special`, `reputation`, `other` (the builder uses the listed report categories; `other` is a fallback value, not produced by the current enum). Rule from the report's QuestCategory rules: class category first, origin (including `Human` code 17), event (specific festival QuestCategory labels or world-event activation conditions), epic, mission, craft, task, delving, neighbour, instance, allegiance, housing, special, reputation, otherwise regional. **After** that rule, any quest whose concrete `event` field is set is always `topic = event`; this keeps Frostbluff/Yule (`category 114`) and the Thorin's Hall Craft Events from staying regional/craft despite evidenced events. A class only from `Usage_RequiredClassList` stays a permission field and does not override the topic of epic, introduction or origin quests; class QuestCategory labels (181) and origin labels (93) define those topic buckets. |
| `class` | `string[]`, optional | Sorted class keys from a class `Quest_Category` label (181 visible: 11 classes; `Beorning` is an origin category) and/or `DefaultPermissionBlobStruct.Usage_RequiredClassList` through `classes.json` (235 visible have a list; 118 overlap; 8 tutorial/bundle quests carry only non-class codes and add none). 290 visible quests have at least one class key; three quests allow several. |
| `origin` | string, optional | Origin category labels: `Hobbit`, `Human` (client label 17, replacing the obsolete `Man` lookup), `Elf`, `Dwarf`, `High Elf`, `Beorning`, `Stout-axe`, `River Hobbit`. 93 visible quests total (80 origin-theme + 13 `Human`). |
| `event` | string, optional | Event key: `yule`, `spring`, `summer`, `harvest_fall`, `farmers_faire`, `midsummer`, `anniversary`, `baggins_birthday`, `generic_festival`, `flower_event`, `durins_day`, `thorins_hall_craft`, `hobnanigans`. A specific festival QuestCategory label wins; otherwise the quest's WorldEvent conditions/objective events are resolved through the festival property-name table in `structure_tables.json` (including winter/spring sub-events). The generic category `Festival` and 25 `category:59` quests without any WorldEvent condition, plus 2 with only skirmish control-point conditions, stay without `event`. |
| `world_event_ids` | `integer[]`, optional | Sorted unique WorldEvent ids from `DefaultPermissionBlobStruct.Usage_WorldEvent_AllConditionList` / `AnyConditionList[].WorldEvent_WorldEvent` and objective `QuestEvent_WorldEvent` fields. Raw ids are kept even when they do not map to an event key. |

### Quest place rule

1. A quest whose existing path has a zone keeps that zone (and path area), and
   `place_sources` names the source that matches it: `quest_category:<code>` when
   the category resolves to that zone, otherwise the position source
   (`did_position` / `locations`) when it agrees, finally `path:<key>`. This
   avoids replacing a precise giver/target position with a broader category
   alias.
2. A theme-path quest (including `theme:other`) is resolved without the path:
   - category alias resolution (`place`, map tree, article-tolerant area match,
     `Mûr Ghala:`/`Draugardh:` suffix zone, plus the explicit single-zone
     category aliases in `structure_tables.json`);
   - if no category zone: an instance-finder cluster label that resolves to a
     zone (`instance_finder.json`);
   - if no cluster zone: a single position zone from the quest giver's
     non-placeholder landblocks or all of the quest's `locations.json` blocks
     (`did_position` / `locations`);
   - all unknown cases stay empty.
   No generic inheritance from another quest's category or tab is done. In
   particular `Human`, `Restoring Draugardh`, `Restoring Mûr Ghala`, `Hytbold`,
   `Task`, `Special`, `Delving` and other multi-zone categories remain empty;
   598 of 761 visible `theme:other` quests have no zone. 163 are filled by an
   explicit category alias (97), category resolution (36), instance cluster (17)
   or single-zone locations (14; one quest carries two contributing sources).
3. `areas` are filled only where a source or the path names a concrete area;
   missing area text is never invented. New `area:*` keys introduced by the
   explicit fields are added to `area_tree` with the client's localized area
   names (English fallback only when the client has no localized text).

### Quest gaps and deviations from the research summary

- Over the 15,122 website-visible quests the updated topic counts are:
  regional 10,165, epic 1,551, mission 699, instance 628, event 652,
  task 540, class 181, craft 154, allegiance 148, neighbour 111, special 99,
  origin 93, reputation 46, delving 42, housing 13. The catalogue keeps 6 extra
  TBD-titled entries that the website hides; including them gives 15,128 and
  regional 10,171. Compared with the earlier 2026-12-14 build, 43 Frostbluff/
  Yule quests moved from regional to event and 19 Thorin's Hall craft-event
  quests moved from craft to event (62 moves; event 590 -> 652).
- `category:59` is 179 quests; `topic:event` is 652; the `event` scalar is
  populated for 625 visible quests and every one of them has `topic = event`.
  Of those 625, 563 were already `topic:event` in the report rule and 62 are
  the moves above (43 regional + 19 craft). 27 of the 179 `category:59` quests
  have no specific `event` key (25 without WorldEvent conditions, 2 with only
  skirmish control-point conditions) but stay `topic:event` through the generic
  `Festival` category. The `event` distribution itself is unchanged:
  anniversary 123, farmers_faire 87, midsummer 86, yule 82, spring 75,
  harvest_fall 65, generic_festival 49, thorins_hall_craft 20,
  baggins_birthday 18, summer 9, hobnanigans 8, flower_event 2, durins_day 1.
- Class: 181 class QuestCategory labels are `topic:class`; 109 other quests
  carry a `class` field only through `Usage_RequiredClassList` (53 epic,
  37 regional Introduction, 19 origin) and keep their epic/regional/origin
  topic. Proof: their `Quest_Category` labels are `Epic - ...`/`The Black Book
  of Mordor`, `Introduction`, `Beorning`/`High Elf`; the class list is a
  permission gate, not their journal topic. Origin labels are always
  `topic:origin` (93, including the 19 with a class permission list).
- `theme:other` now fills 163 visible quests from the evidenced sources above,
  more than the report's illustrative 120/24 grouping; the remaining 598 stay
  empty. No multi-zone invention is made.
- `Human` code 17 is recognised as origin; the path builder is untouched, so 13
  Human quests keep their previous paths while `origin` is `Human`.
- Quest zone keys after the change include 13,942 single-zone visible quests and
  1,180 without a zone (over 15,122; 13,948 / 1,180 over 15,128). The report's
  section 5 did not enumerate a final quest zone total; this is the measured
  output of the rule.
- The path zone of all 12,061 website-visible regional quests is preserved
  exactly by the explicit `zones` field; the additional 1,881 zoned theme-path
  quests come from evidenced aliases/clusters/positions.

## Lua output

The Lua writer emits language-neutral structure fields under short keys
documented in [`lua-format.md`](lua-format.md). `path` (`p`) stays unchanged;
empty structure lists are omitted and `place_sources` stays JSON-only. The same
fields are identical in `Deeds_<lang>.lua` / `Quests_<lang>.lua` for EN, DE and
FR.

## Reference tables and deterministic output

`llb/catalogue/structure_tables.json` is a checked-in reference table with its
sources recorded in the `sources` object: Companion `MobDivision.xml` zone
prefixes, Companion `worldEvents.xml` festival names and topic patterns, the
Companion `DeedsLoader` type codes, the client AccomplishmentUIFilter labels,
quest category event/alias rules. Inputs are read read-only; `raw.jsonl` is
streamed only for record `70008CDB`, `classes.json` for the class codes,
`instance-finder.json` for instance clusters, and the existing export/enums,
landblocks, positions and area files. All output lists are sorted and deduped;
sets never reach JSON in iteration order. The normal `llb.catalogue.all` build
records the hashes of `raw.jsonl`, `classes.json` and `instance-finder.json` in
`catalogue.json`'s `sources` alongside the existing inputs.


## Area tree migration (2026-12-15, catalogue schema 2)

The visible order keeps 8 regions and 78 zones. The third level is now complete
from the client's 679 class-690 area rows: every playable client area sits under
the zone named by its client territory's English name (78 exact matches); the
four other client territories (`Seamia`, `Hithaeglir`, `Unassigned`,
`Rohan - Wildermore`) carry only hidden test/placeholder rows or nothing.
Duplicates with the same zone and English name merge into one node with all
matching client IDs in `client_ids`; client areas named exactly like their
own zone merge into the zone node (9 zones); 8 hidden test/placeholder nodes
carry `hidden: true` and `hidden_reason`. 28 existing special category names
remain in addition to the 610 client-derived area nodes.

Legacy area keys removed from the previous build are listed in
`catalogue.json`'s `area_aliases` (21 entries: 13 old multiple assignments plus
8 spelling variants). `place` and the structure builder resolve a category to
the client area's real territory, including the client's `(King's Gondor)`
variant; `path`, `regions`/`zones`/`areas`, `place_sources` and `located_in`
edges use only canonical keys. Thematic paths are unchanged. The raw client
geography entity `areas.json` keeps all 679 rows with localized names,
territory/region, icon and status; rules and counts are in
[`sources.md`](sources.md).


## Epic story model (2026-12-15, catalogue schema 3)

`llb.catalogue.epic` derives chains, books, chapter stations, variants,
instance parts, alternative choices and side content from the client's
`QuestCategory`, quest links and titles. It adds a per-quest `epic` object and
top-level `epic_chains`/`epic_stations` to `catalogue.json` without changing
structure fields, raw progress, `pq` or `next_quest`. See
[`catalogue-epic.md`](catalogue-epic.md) for the complete field contract and
consumer recipe.
