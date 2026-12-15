# Catalogue sources

One row per output field: where it comes from and whether the catalogue stores
it or derives it. This file grows with every entity. A field that is not listed
is not part of the neutral catalogue.

## Quest and deed requirements (`edges-<language>.json`)
`llb.catalogue.build` reads `DefaultPermissionBlobStruct` from both the quest
and deed client records. `llb.catalogue.requirements` emits only conditions with
an evidenced value as `requires` edges: race codes resolve through the eight
client race records; faction, profession, trait and effect IDs come directly
from their permission fields; glory rank and level cap remain numeric; world
events use their client IDs and the number of conditions per event. Trait and
world-event lists retain their `and`/`or` operator. Craft proficiency and
faction tier are edge attributes, not separate edges.

`races.json` reads `../lotro-data/races-raw.json`. The localized
`RaceTable_MonsterPlayExaminationName` is a client examination phrase, not an
official display name: its article and `[n]`/`[m]`/`[f]`/`[v]` gender tags are
removed and its first letter capitalized to derive a localized folk noun. A
missing phrase stays empty. `key` follows ascending client race-code order and
the website `RACE_KEYS` sequence. `professions.json` copies the localized
profession labels from the recipe export. `world_event` is an external target:
there is no name entity file for it.

`requires_other` is retained for compatibility and derived from permission
conditions; it is true when a supported `requires` condition exists, and also
continues to flag unsupported non-quest conditions. The blob contains no
difficulty condition, so difficulty requirements are not inferred.

## Creature targets and counted entries (`targets`, `counts`)

`llb.catalogue.build` walks `Quest_CompletionConditionArray` of every quest and
deed objective and keeps two ids per objective: `QuestEvent_MonsterDID` and
`QuestEvent_QuestComplete`. Every event kind counts, not only the defeat event
(`QuestEvent_ID` 22); the events 26, 56 and 57 name creatures too. The ids stay
as `[objective index, id]` rows in the detail file (`monsters`, `completes`) and
`llb.catalogue.format.write_edges` turns them into edges, one per pair, with the
first objective that names the target.

- `targets`: quest, deed → `mob`. The target is the client's creature record
  (class 1723). `mobs.json` names it; the edge carries no name. A creature the
  mob stage does not hold goes to `unresolved`.
- `counts`: deed → quest, deed. The target type comes from the catalogue ids,
  because quests and deeds share one id space — 3.587 of the counted targets
  are deeds, not quests. It means "the deed is advanced by completing that
  entry", never "the entry requires the deed"; prerequisites stay in
  `prerequisite`.

`warband_candidate` on a quest or deed is the English title prefix
(`Warband`/`Warbands`) and nothing more. The client has no warband object: no
property name, no quest arc and no used map-note type says "warband". The field
is a documented hint with its evidence, never a group id; entries it marks are
still only related through `targets` and `counts`.

## Locale archives: what is a string table

`client_local_<LANG>.dat` holds one record per id above `0x25`. Only entries in
the `0x25` range are string tables (`llb/dat/strings.py`, `is_string_table`).
The rest are other records, and every one of them starts with its own id and a
length: `0A000754` begins `54 07 00 0A 12 DD 00 00` — id `0x0A000754`, then
`0x0000DD12` = 56.594 bytes, then `OggS`. Reading such an entry as a table gives
"Unexpected string table marker: 56594", because the marker position holds that
length.

Measured in `client_local_English.dat` (318.059 entries): 286.762 string tables,
30.707 Ogg audio records (`0x0A`), 303 records of `0x22`, 228 of `0x41`, 45 of
`0x42` and a handful of singletons (`0x0E`, `0x1D`, `0x30`, `0x40`, `0x58`,
`0x78`, `0xFF`). The second field of a table is 1 in the English archive and 0
in the German and French ones; `load_string_table` accepts 0–2.

## Skills (`skills.json`)

`exporters/export_skills.py` reads the class 827 records from the client inventory;
`catalogue/skills.py` keeps id, kind (`skill`/`travel`/`mount`/`pet`), the
localized name (trailing marks removed) and description, the description key,
icon, category with its `SkillCategory` label, cooldown, action duration,
harmful flag and the travel link. The full skill entity (details, attacks,
effects) is a later stage.

13,620 skills. Names, icons and categories match `skills.xml`; descriptions
match the labels after unescaping. Drift: two skills the client dropped
(1879534307, 1879534313), one newer skill (1879411297) and one description
rewritten in all three languages after the lore file (1879532416, Têtikir
Guidance, `tests/test_skills.py`).

## Inputs refreshed for the 09.12.2026 client

`placed-2026-12-09/raw.jsonl` is a fresh scoped export of every record that has
a position (51,585 ids taken from `did-positions-2026-12-09/positions.jsonl`,
1.5 GB), replacing the 03.11. export. The deed hunting hints stay identical
(222 deeds, 14,977 points), so the older export was never wrong, only older.
`effects-raw.json` now also carries every class-755 effect record
(3,781 records, 7.2 MB) next to the referenced ones; the catalogue stage still
keeps only the effects a set, trait or item points at.

## Emotes, dungeons and housing

`exporters/export_emotes.py` reads all 276 class-1049 records: command
(`Emote_CommandString`, a text object whose English form is the command),
description, source text, `Emote_MustBeGranted`, `Emote_AllowedWhileMounted`,
`Emote_HideInEmotesPage`, `Emote_WebStoreItem`, `Emote_MTXExclusive` and the
icon. The catalogue also keeps the four chat message templates
(`first_person`, `third_person`, `first_person_target`, `third_person_target`)
from `Emote_Message_*`; runtime placeholders such as `${NAME}` stay in the
template. The record itself carries the store and hidden sources:
`hidden` is `Emote_HideInEmotesPage == 1` (25 emotes), `store` is a nonzero
`Emote_WebStoreItem` (67) and `store_exclusive` is `Emote_MTXExclusive == 1`
(43, all also `store`). 276 emotes, 276 with command, 147 granted, 121 usable
mounted. Nothing is taken from Red Book.

`exporters/export_dungeons.py` reads all 1,325 class-691 records: the client's
own set of interiors, not our instance-finder selection. The stage keeps name,
parent (28 records), minimum level (all 1,325), summoning/outfit flags and the
map data ids. `Area_RequiredCharacteristicDID` is kept as `requires` (117
dungeons, two traits) and resolved against `traits.json` when the trait is in
the build. One Yule record ("Falinda Gawkes's House") carries a German
label only; the stage fills the other languages with that text.

`exporters/export_housing.py` reads the 227 class-1181 houses, the 13
class-1956 neighbourhood templates they name and the class-1952 house-list
records the templates reference. The stage keeps address, description,
homestead, house type (the client's HouseType enum), value tier, premium and
kinship flags, characteristics and telepad. The 35 characteristic ids resolve
to their trait names in `characteristic_traits` (225 houses); the raw ids
remain in `characteristics`. Three houses carry the client's
`FIXME: Add Description` placeholder; it is dropped, never published.
Prices stay out: they live in the HousingControl record, which this reader does
not resolve.

Each `homesteads` entry now also carries the template's own numbers:
`house_plots` is the length of `HouseList_HouseArray` in the referenced
class-1952 record (13 templates: Bree-land 30, Shire 30, Thorin's Hall 30,
Falathlorn 30, Kinship Keep 1, Rohan 16, Belfalas 24, Eastfold 11, Kingstead
11, Estate Test 2, Erebor 20, Lyndelby 13, Rivendell 7), `initial_instances`
(`NeighborhoodTemplate_InitialInstances`, 1–50), `rollout_step`
(`NeighborhoodTemplate_RolloutStep`, 1–10) and `occupancy_threshold`
(`NeighborhoodTemplate_OccupancyThresholdPercentage`, 0.7–1.0). The existing
`houses` count still counts the class-1181 house definitions assigned to the
template (227); Bree-land has 32 of those but only 30 plots in its house list
(two extra records, "2 Rubin Road" and "2 Mithril Way", carry only the FIXME
description and are not in `HouseList_HouseArray`). There is no reliable
static total of neighbourhoods: `NeighborhoodTemplate_InitialInstances` and
`rollout_step` are instance-spawn parameters, and the client's
`NeighborhoodDirectory` (3,248 named entries across all templates) is not a
count of currently open neighbourhood instances. No `neighbourhoods` field is
therefore derived.

**Mob placements.** `llb.catalogue.mobs` now joins `positions.jsonl` through the
landblock areas: 17,805 of 20,838 creatures carry 201,486 recorded placements.


## Cosmetic pets (`cosmetic-pets-raw.json`, `cosmetic-pets.json`)

A cosmetic pet is a class-827 skill with `Skill_Category` 145 (626 on the
09.12.2026 client). `exporters/export_cosmetic_pets.py` follows the chain:
`Skill_Toggle_Effect_List` → class-734 effect → `Mod_Array` →
`CosmeticEntity_CosmeticPet_ForwardSource` → class-3698 companion record →
`CosmeticEntity_CosmeticEntity` → class-1723 model. The skill's
`Collection_Piece_SourceDesc`, `Collection_Hide_Entry` and
`Collection_Webstore_Item` are the collection panel's own fields.

625 pets reach a companion and a model; one carries a class-718 toggle effect
without `Mod_Array` and therefore no companion. The skill and companion
records are kept whole; the model records are trimmed to `Name` and the six
`Agent_*` classification fields, because the full creature record carries
hundreds of combat properties a pet page never shows. `llb.catalogue.cosmetic_pets`
joins them with the client's Genus/Species/SubSpecies/Alignment/CharacterClass
enums and with the collections whose piece list names the skill: 626 entries,
99 hidden, 55 store pets, 29 in a collection, all with German, English and
French names.

Limits: `Agent_Genus` is a bit mask (8192 on most pets), so many entries have a
code without an enum name; the number is kept, never a guessed label. The
"tricks" the Red Book lists are not part of these properties.

## Reputation modifiers (`reputation-modifiers-raw.json`)

`exporters/export_reputation_modifiers.py` reads the inventory's 69 class-5739
records and the 114 factions (class 1889). A modifier carries
`AccountModifier_Name`, `AccountModifier_Description`,
`AccountModifier_IsVIPExclusive` and a tier list of
`Reputation_AccountModifier_Tier` / `…_FloatMod`; a faction points at its
modifier with `Reputation_AccountModifier`. All 69 factions that name a modifier
find their record; 69 of 114 factions have one, and every record is marked
VIP-exclusive with 221 tier steps in total.

**The name is misleading.** The property says "account", the records describe a
standing bonus that steps with the reputation tier (Algraig: tier 5 +10 %,
6 +17,5 %, 7 +25 %). It is not a shared reputation across characters, and the
catalogue and the site do not rename it to "account-wide". The high-water
property id is kept for a later comparison; no point threshold is derived.

## Allegiances (`allegiances-raw.json`, `allegiances.json`)

`exporters/export_allegiances.py` reads the client's seven class-4106 records
(the inventory holds exactly seven, no directory id needed). Each names the
allegiance and its description, a group code, `Allegiance_MinimumLeveltoStart`,
thirty deeds (`Allegiance_DeedList`), one travel skill and its tab icons. The
group label is the client's own enum `AllegianceGroup` (587203638, now in
`enum-names.json`): 1 Mordor, 2 Gundabad, 3 Umbar.

`llb.catalogue.allegiances` resolves every deed through the catalogue's deed
list and the travel skill through `skills.json`: 7 allegiances, 210 deed links
and 7 travel skills, none missing. The pledge level is the client's minimum
level (20, 110 or 140). The advancement curve (`Allegiance_Advancement_Progression`,
two curve records) is not read: its data is a table, not record properties, so
no point threshold is invented.

## Hobbies (`hobbies-raw.json`, `hobbies.json`)

`exporters/export_hobbies.py` reads the hobby records themselves: the client
inventory holds exactly two class-2131 records (Fishing, Birding), so no
directory record and no id list is involved. Each hobby record names its five
titles (`Hobby_TitleList`, with the proficiency the title needs), its item list
and one find profile per territory (`Hobby_TreasureProfileList`: territory id,
profile id). The profile (class 2153) lists the items that can turn up with
`HobbyRewardProfile_MinProficiency`, `…_MaxProficiency` and a selection weight.
The territory is an area record (class 692) with the localized `Area_Name` —
the same names the catalogue's area tree carries ("Croftlands", "Entwash").

The raw export holds 2 hobbies, 75 profiles, 86 area records, 10 titles, 584
items (470 bird records, 110 fishing catches and the 4 tools/guides) and 470
bird type codes. `llb.catalogue.hobbies` turns that into `hobbies.json`: one
entry per hobby (name, minimum level, icons, titles, item ids) and
`item_sources`, the areas an item is offered in with its proficiency window and
weight. All 580 collectible items resolve to a catalogue item and all 86 area
names equal a catalogue area name; the 4 tools (Basic Fishing Rod, Basics of
Fishing, Basic Birding Kit, Basics of Birding) carry no profile and stay out of
the find areas.

Limits: the weight is the profile's draw weight, never a probability, and the
window is the proficiency range the game states. `Hobby_Birding_BirdType` is a
per-bird numeric type (470 distinct codes on the 09.12.2026 client); its client
Enum Mapper 587203737 (`HobbyBirdType`, 475 literal entries) supplies the exact
identifier text as `bird_type_label` in `birds.json`. `Hobby_Birding_BirdCall`
is a numeric Data File ID (65 distinct sound codes); the client has no text or
localization table for it, so it stays numeric. The bird `Description` block
still supplies the separate localized class/subclass/type wording. Detailed
catch chances per proficiency step are not part of the export.

## Birds (`hobbies-raw.json`, `birds.json`)

`llb.catalogue.birds` selects the birds from the raw hobby export without any
external list: a bird is a class-796 item record with a positive
`Hobby_Birding_BirdType`. That selects the 470 records whose English
`Description` is the five-line bird block; the 110 fishing catches carry 0 or
no bird type and stay out (the 4 tools/guides have no profile either).
All 470 have names in DE/EN/FR (`Name`, cleaned of the client's `[e]`/`[fn]`/
`[mn]` tags with `llb.catalogue.names.clean_name`), all have an
`Hobby_Birding_ElvishName`, a bird type, a bird call and an `Item_Quality`.

The `Description` block is localized client text and is parsed per language;
no enum or invented label is used:

| Field | English label | German labels | French labels |
|---|---|---|---|
| `class` | `Class:` | `Klasse:` | `Classe :` (NBSP before colon) |
| `subclass` | `Subclass:` | `Unterklasse:` | `Sous-classe :` |
| `type` | `Type:` | `Gattung:`, `Familie:`, `Type:` | `Type :` |
| `found_in` | `Found in:` | `Fundort:`, `Fundorte:` | `Emplacement :` |
| `habitats` | `Habitats:` | `Lebensraum:`, `Lebensräume:` | `Habitat:`, `Habitats :` |

All five English fields are present on all 470 records. German uses `Familie`
and `Type` on some records and the plural label variants `Fundorte`/
`Lebensraum`; French has one empty `Sous-classe` value, which stays absent
rather than filled. The original localized block is kept as `description` with
real line breaks beside the parsed fields. `Hobby_Birding_ElvishName` is split
at its line break into `elvish_name` and `elvish_gloss` (the parenthesized
translation removed); the Elvish line differs between the language texts on 77
of 470 records (`Sommor luillaeg` DE/EN vs `Sommor luinnim` FR on `7006B443`),
so it is kept per language.

Quality resolves through the client's `ItemQuality` enum
(`enums/enum-names.json`, table 587202663): `quality` carries the code, the
item-export key (`COMMON`, `UNCOMMON`, `RARE`, `INCOMPARABLE`; no bird has
`LEGENDARY`) and the localized enum label. The 470 birds split 107 COMMON, 231
UNCOMMON, 99 RARE and 33 INCOMPARABLE. Icons come from the record itself:
`icon` is `Hobby_Reward_Icon` (identical to `Icon_Layer_ImageDID` on all 470),
`icon_large` is `Hobby_Reward_Icon_Large` and `icon_background` is
`Icon_Layer_BackgroundDID` (all 470 carry the same background 1090531524).

Relations are evidenced, not guessed:

* The bird `id`/`item_id` is the class-796 item id; all 470 ids exist in
  `items.json`. The item carries the same id, name and description.
* `hobby`/`hobby_id` come from the hobby find profiles: all 470 birds appear in
  the `birding` profile (`7006B1F4`), and no other hobby.
* `areas` come from the bird's rows in `hobbies.json` `item_sources`: 576 area
  links (1–4 per bird) with the profile's proficiency window (`min_proficiency`,
  `max_proficiency`) and selection weight (`weight`). Each row keeps the area
  record id and localized `names`; when the three names equal a catalogue area,
  `catalogue_area` and the `area_tree` key (`area_key`) are attached. All 576
  rows resolve to a catalogue area key (for example `zone:Bree-land` and
  `zone:The Lone-lands` for the Jackdaw `7006B434`).

`Hobby_Birding_BirdType` resolves through the client enum 587203737
(`enums/enum-names.json`, `HobbyBirdType`): 475 literal entries (0 `Undef`, 1…475
with gaps at 3, 4, 381 and 406); all 470 used codes resolve and their labels are
distinct (`106 jackdaw`, `107 skylark`, `1 Brambling`, `7 orthon_drake`). These
are exact client enum identifiers, not localized display names, so the field is
`bird_type_label` beside the numeric `bird_type` and is not a translation table.
`Hobby_Birding_BirdCall` is a Data File ID; all 65 codes resolve in
`client_general.dat` (ids `0x2A00E8C7`–`0x2A00E93C`) to short sound records
whose internal effect names are `sfx_bird_*` (704702735 → `sfx_bird_crow`,
704702670 → `sfx_bird_lark`). Those are developer sound identifiers, not
player-facing or localized names, so `bird_call` stays numeric and no name
field is published.

Nothing comes from Red Book. Deliberately not invented: a localized bird call
name or playback table, a catch probability (the profile carries a draw weight,
not a chance), or a species mapping for the Description `type` beyond the
client's own localized wording.

## Icons (`item-icons/`)

## Icons (`item-icons/`)

`exporters/export_item_icons.py` decodes the 32×32 surface records the
catalogue references. It reads item icons by default; `--kind mounts` reads
`mounts.json` instead, including the icon of each rider-size variant, so the
website can show mount tiles from the same folder. Existing files are skipped.

    python3 exporters/export_item_icons.py \
        --items "$HOME/.cache/llb-catalogue/mounts.json" --kind mounts \
        --output ../lotro-data/item-icons

## Classes (`classes.json`, `class-enums.json`)

`export_classes.py` reads the class directory `0x7900020E` and the 12 class
records. `catalogue/classes.py` rebuilds `classes.xml` and the derived item
enums:

| Field | Source |
|---|---|
| `id`, `code`, `name`, `abbreviation`, `description`, icons | class record, `AdvTable_ClassInfo` |
| `key` | class code through the Companion class keys |
| `tag` | `CharacterClass` enum label, text in brackets |
| `tactical_dps_stat_name` | `AdvTable_TacticalDPSName` |
| `trait_tree_id` | class nature -> tree id (`trait_tables.json`) |
| `armour_type_for_mitigations` | `AdvTable_ArmorDefense_Points_CalcType`, else the per-class default |
| `min_level_for_dual_wield` | `Inventory_AllowSecondaryWeapon` mod in the class traits |
| `weapons`, `armour` | trait categories and `Inventory_AllowedEquipmentCategories` |
| `traits`, `skills` | `AdvTable_ClassCharacteristic_List`, `AdvTable_AvailableSkillEntryList`; skill names join `skills.json` |

The derived enums mirror `MainDatEnumsLoader`: `ArmourType` with codes 0-5,
`WeaponType` with the equipment category codes, and `DamageType` with every
enum code (keys only where the Companion defines them). All 12 classes match
`classes.xml` in attributes, texts, proficiencies, traits and skills, and the
three enums match their lore files in codes, keys and DE/EN/FR names
(`tests/test_classes.py`).

## Loot tables (`loot-tables.json`)

`exporters/export_loot.py` reads the ten loot record classes (items tables, treasure and
trophy lists, weighted and filtered tables, relic lists and groups; 25,007
records) with the property names on array elements, which the shared backend
flattens. `catalogue/loot.py` writes the same table map Companion's
`loots.xml` carries: kind plus entries with `weight`, `dropFrequency`,
`itemId`/`treasureGroupProfileId`/`trophyListId`, quantity, group drop and the
filter attributes.

- Drop frequencies come from the client's `LootGenControl` record
  (`0x70006CB6`), stored in `loot_frequency.json`; 56 codes.
- Item references are filtered through `items-meta.json` like the Companion
  item manager; profile references may be items tables or treasure lists.
- Filters resolve `Agent_Class`, `Agent_Species`, `ze_skirmish_difficulty`,
  `WE_Player_Level_Cap` and the level range on `ze_skirmish_level`/
  `Advancement_Level`.
- All 21,816 lore tables are present with the right kind and match entry by
  entry, except 16 tables the client edited after the lore file was generated
  (`tests/test_loot.py` names each one). Tables the client no longer
  references are kept.

## Containers (`containers.json`)

The consumer catalogue is built with `python3 -m llb.catalogue.containers
--output ~/.cache/llb-catalogue`. It reads neutral
`~/Developer/Lotro/lotro-data/containers.json` and `loot-tables.json`, plus
`items.json` for localized container names. Its 5,736 container records include
the name, detected tier and loot rows. Loot resolution follows the client table
rules for weighted entries, independent `dropFrequency` rolls, filtered
alternatives and class/difficulty conditions. `container-edges.json` contains
one `dropped_in` edge per unique container/item pair (276,557 pairs); class
specific chances remain in `containers.json`, not on the edge.

`exporters/export_containers.py` reads the records of the container classes 794 (gameplay
containers), 796 (items that carry loot or a relic) and 2814 (packages) and
keeps the ones with container properties; it also dumps the usage effects so a
scroll's discovery treasure list can be resolved. `catalogue/containers.py`
writes the same character a `containers.xml` element carries: `trophyListId`,
`treasureListId`, `filteredTrophyTableId` (1–3), `barterTrophyListId`,
`weightedTreasureTableId`, `customSkirmishLootTableId`, the open and binding
policy, `useCharacterForScaling`, and `relicId`/`relicsListId` for relic
containers.

- Names come from `items-meta.json` (a chest is an item), `[...]` marks removed.
- Every table reference is checked against `loot-tables.json`, like the
  Companion container loader; a reference to a missing or foreign table is
  dropped.
- 6,263 containers (5,736 loot, 527 relics). All 6,262 lore containers match in
  kind, name and every attribute but one: the client's "Sack of Presents"
  (700330A3) no longer carries `PackageItem_BindAllItemsToAccount`, so its
  `bindingPolicy` is gone. One extra entry is a newer discovery treasure list
  (`tests/test_containers.py`).

## Skill effects (`skill-effects.json`)

`llb.catalogue.skills` now records every effect a skill applies: the user,
critical, toggle and toggle-user lists plus the four attack hooks
(`Target`, `CriticalTarget`, `PositionalTarget`, `SuperCriticalTarget`). Effects
carry either a `Skill_Effect` or a `Skill_Toggle_Effect` field.
`exporters/export_skill_effects.py` reads those 9,633 records (class 737) and
keeps `Effect_Name` in DE/EN/FR.

- 9,861 of 13,620 skills apply an effect; the ids are on the skill entry.
- All 289 travel skills match `skills.xml` in effect id and name — that is the
  "Hunter Travel to Thorin's Hall" a travel skill links to its station with
  (`tests/test_skill_effects.py`).

## Quest giver names (`quest-giver-names.json`)

Quest records read `Quest_IsShareable` and `Quest_IsRaidQuest` as the catalogue
booleans `shareable` and `raid`. `shareable` follows the client default-yes
semantics: it is true when the property is absent or nonzero, and false only
for an explicit `0` (7,301 explicit zeroes; 8,391 absent properties in this
export). `raid` is true only for `Quest_IsRaidQuest == 1` (1,139 quests).
Neither flag is read on deed records.
The remaining quest flags are JSON-only fields when the client sets them:
`contains_instance_quest` (`Quest_ContainsInstanceQuest`, 507), `can_bestow_inside_instance`
(`Quest_CanBestowInsideInstance`, 356), `show_raid_in_journal` (`Quest_ShowRaidInJournal`,
307), `auto_share` (`Quest_AutoShare`, 61) and `pay_to_repeat_cost`
(`Quest_PayToRepeatNow_Cost`). They do not change the Lua record.

`Quest_PayToRepeatNow_Cost` is a plain client Int (property 268456517, type 15)
with no enum, data-file link or unit metadata. 1,052 quest records carry it:
961 state 5, 22 state 10, 20 state 1, 11 state 3 (1,014 positive quests) and 19
each state -1 or 0; `llb.catalogue.build.quest_flags` publishes only the
positive numeric value as `pay_to_repeat_cost` and omits -1 and 0. No currency
unit is published, because no client source proves one: the property itself is
only a number. The 0x25027719 UI message table (Mithril Coin purchase flow)
carries "Reset this Quest" / "Purchased a quest reset for |." beside "Mithril
Coin Balance", and the general error table puts "The quest could not be
immediately repeated." (0x25034106) near "Not enough mithril coins to complete
purchase." (0x2503410f). Those strings are hints that quest resets are bought
with Mithril Coins, but they do not bind `Quest_PayToRepeatNow_Cost` to that
currency; the unit stays unproven and the field is numeric.

A quest's bestower is the dispenser role at objective 0 with action 6
(`Quest_RoleArray`), with `Quest_BestowalRoles` as the fallback. Most bestowers
are NPC records, but some are quest objects that no other neutral export
covers. `export_quest_givers.py` reads the record of every bestower and writes
its name per language, the class index, the occupation title and — for NPC
records — the gender from the name's `[m]`/`[f]` tag.

- 5,321 bestowers with names in all three languages.

`llb.catalogue.build` projects these localized names to `npcs.json` (id plus
DE/EN/FR `name`) and uses the corresponding id for `bestowed_by` edges. The
edge uses the first named NPC from the objective-0/action-6
`Quest_RoleArray`, falling back to `Quest_BestowalRoles`, matching the
catalogue's `giver` field. Missing ids or names do not produce an edge.
`next_quest` produces the directed `follows` edge; `previous_quests` is its
derived reverse and is not written as a second edge kind.

## NPC directory (`npcs.json`)

```sh
python3 exporters/export_npcs.py \
    --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
    --inventory ../lotro-data/full-dat-en-de-fr-2026-12-08/inventory.tsv \
    --output ../lotro-data/npcs-raw.json
python3 -m llb.catalogue.all --output ~/.cache/llb-catalogue
```

`exporters/export_npcs.py` reads every class-1724 record and writes the fields a
directory page needs: the localized `Name`, `OccupationTitle` and
`NPC_ActionPicker_GreetingString`, the gender from the name tag, the
`QuestDispenser_ActiveQuests` roles, the `Vendor_ItemList` (a JSON string in
some records, a list in others), `Barter_ProfileArray`,
`Travel_Stablemaster_MustBeDiscovered`, the `NPC_Is_*Banker` flags and
`SkillTrainer_Class`.

`llb.catalogue.npcs` then writes `npcs.json`, replacing the name-only projection
of the catalogue stage:

- `roles`: `quest_giver`, `vendor`, `barterer`, `stable_master`, `vault`,
  `shared_storage`, `wardrobe`, `trainer`. A quest with a `bestow*` role wins
  over the `npctalk`/`npccomment`/`npcitemcollection`/`detect` roles that put it
  in `part_of`.
- `trainer`: the class code and its DE/EN/FR class name from `classes.json`
  (Thorin's Hall's Champion trainer is code 172).
- `positions`: every placement from `positions.jsonl` with region, instance,
  cell, block, map coordinates, content layer and the `area_id` from
  `landblock-areas.json`. A position without a landblock assignment keeps no
  `area_id`; it is not dropped.
- Quest bestowers that are not NPCs (bulletin boards, creatures, objects) stay
  as entries with `bestower: true` and their client `class`, so every
  `bestowed_by` edge target has a name. They carry no `gives`: the quest-side
  edge is the authoritative relation there.

On the 09.12.2026 client: 16,935 NPCs plus 625 non-NPC bestowers, 17,197
placed, 59,746 positions (50,845 of them in content layers) and 59,744 with an
area. 5,325 entries give quests, 1,428 are vendors, 1,098 barterers, 443 stable
masters, 266 trainers, 29 vault-keepers, 27 offer shared storage and 27 a
wardrobe.

## Deed requirements (`deed-requirements.json`)

A class or race deed does not carry its requirement on its own record. The
client keeps two directories: `0x7900020E` lists the advanced class records,
each with its class code and an accomplishment directory whose
`Accomplishment_List` names that class's deeds; `0x7900020F` does the same for
the races. `export_deed_requirements.py` reads both and writes deed id -> class
code / race code.

- 529 deeds (all 12 classes and the eight races).
- 202 legacy class deeds (the old Burglar line) are in no directory of the
  current client any more; Companion's deed file still marks them, so those
  rows lose their class in the class catalogue.

## Map definitions (`map-definitions.json`)

`export_map_definitions.py` reads the client's main UI layout (`0x22000041`,
`llb.dat.uilayout`) from `client_local_English.dat`. The map window element
(268455092) holds the map tree: each entry names its id, name, image, scale and
the block/pixel offsets its picture starts at. The frame is the origin plus the
picture size divided by `scale * 200`; the picture size comes from the JPEG in
the client data (`client_surface` and its auxiliary parts included). The child
UI elements of a map element become the map links.

Interior maps are the dungeon records: `Dungeon_MapData` names a resource
record whose `UI_Map_GameMap` carries the same geometry; the dungeon basemap id
is the image.

- 232 parchment maps and 1,324 interiors, exactly Companion's map list and
  1,556 frames; images all equal, 1,553 frames equal within 0.01, and three
  "Ost Morthil" basemaps carry an older scale in Companion's maps.xml.
- 783 links: 774 of the 787 plain links of `links.xml` identical, 13 missing
  (reverse parent/child links), 9 extra. The overview links used for the
  bounds fit are complete.
- 2,744 door links from the type-1 map notes (source, destination dungeon,
  position). Companion collapses near-identical notes per content layer into
  1,770 rows; the site needs one entrance per place, so the client's rows are
  kept and the map app draws 134 more entrance dots.
- Names come from the UI strings per language; they match the basemap labels
  except for typography (typographic quotes, real line breaks) and marks.
- 32 interior frames differ from the old XML reader because several dungeons
  can share one basemap: the neutral table keeps each dungeon's own frame
  instead of aliasing it to the last dungeon with that image.

## Resource markers (`resource-markers.json`)

`export_resource_markers.py` reads the landblock generators: a `GeneratorPoint`
entity (type 3) is linked (`Generator_PositionSet`, type 7) to a weenie whose
`Generator_ProfileDID` resolves — recursively through entry, profile-definition
and one-of lists with weights and the position-set limit — to the DIDs that can
spawn there. A DID is a node when its record is a gameplay container
(`WeenieType` 259) with `Craft_Resource_Type` other than 0/1/4 (profession and
tier from `Usage_RequiredCraft*`), and a crop when it is an item (129) with the
crop flags (category 77, outside the Vorkommen layer). The map note record
(`0x0E000006`, `client_general.dat`) is read as a second source.

- 180 kinds, the same as Companion's `resources.xml`. Category 50: 670,139 of
  the 670,158 placements are identical; 19 stay missing (0.003 %) and 83 are
  extra (client nodes Companion filters out). Category 77: 783,365 of 783,365.
- Sources: landblock generators, the quest target positions (client geo data,
  world and content layers plus achievable entries) and map notes.
- Markers keep their region: two regions share the same coordinates (Gondor
  repeats), so the same spot exists twice and both rows are written.
- Coordinates are stored as the double of the float32's shortest text, because
  the site rounds to three decimals and a value at the .xxx5 boundary would
  otherwise move by one step.
- `parentZoneId` follows Companion's `Landblock.getParentData`: a cell's
  dungeon, else the block's, else — for points without a cell inside a block
  with dungeons — the nearest cell when the point lies below the block's centre
  height from `llb.dat.heightmap`. It matches for all 667,741 comparable
  markers.

## Map markers (`map-markers.json`)

`export_map_markers.py` builds the whole marker table the map layers, chest
places and instance enemies use. Four position sources feed it, in Companion's
order: map notes (`0x0E000006`), quest map notes (`0x0E400000`), quest target
positions (the geo record) and landblock generators. A DID is identified by the
class index at offset 4 of its record; `MarkerUtils.accept` drops engineering
objects and placeholder names, and the class index maps to the client's
category (70 NPC, 71 monster, 72 container, 73 item, 74 landmark, 75 hotspot,
76 door, 78 critter). Resource nodes and crops are overridden to 50 and 77,
critters detected by weenie/species or the known animal NPCs, and a map note's
type bit set names its own category. Duplicate markers on one DID and position
keep the more specific category (`MarkerDuplicatesRemover`).

- 4,657,092 rows and 48,536 kinds. Category 50: 670,139 of 670,158 identical,
  19 missing, 83 extra; 77 complete; 72 within 20 rows; 70, 73, 74 and 78
  within 41 rows each.
- Category 71: 1,992,183 of 1,992,916 (712 extra, 1,445 missing). The missing
  spots sit at shared generator coordinates whose profile the installed
  Companion data resolves to more DIDs than the current client; the table is
  rebuilt from today's client, so those rows are drop-outs of an older export.
- Names are the client's own per language (typographic quotes, no list marks),
  so the site no longer needs `maps/labels/<lang>/markers.xml`.

The catalogue builder (`llb.catalogue`) uses the same tables: `--landblocks`
takes `landblock-areas.json` (block -> area for the territory fallback) and
`--map-definitions` is hashed into the source manifest. With both, the produced
`catalogue.json` is identical to the build from `landblocks.xml` and the map
XMLs; only the manifest's source names differ.

Where a category names a place the area records do not carry (e.g. `March of the
King`), the builder asks the map tree: the first map below the region is the
zone, a deeper map is its sub-area. The region comes from the map's own region
id and its overview map, never from a parent link — the newer maps hang below
Mordor in the tree while belonging to another region, and following that link
would file 104 Rhûn deeds under Mordor. Where the client has no overview map for
a region (region 6, Rhûn, as of this export), the catalogue says nothing and the
entry stays without a place. A zone the area records do not know is not invented
into the tree. The build of 07.12.2026 places 50 deeds and 1 quest that way; no
entry loses a place and none moves to another region.

## Landblock rooms (`landblock-rooms.json`)

A landblock info (`0x80200000 + region*0x10000 + blockX*0x100 + blockY` in
`client_cell_<region>.dat`) is parsed from start to end as Companion's
`LandblockInfoLoader` does: cross links, header indices, cells (a cell may name
its own dungeon in its properties), static entities, entity links, block
properties (the block's `Dungeon_DID`) and weenies. The whole record must be
read to stay in step; an earlier parser skipped the cross-link block with the
wrong size, which is why cells stayed empty for blocks with links.

- 1,302 blocks carry a room or cell dungeon.
- All **1,255 block dungeons** and all **15,781 cell dungeons** equal
  `landblocks.xml` (test). The old signature search had invented a room for five
  blocks and named the wrong one for four (e.g. 1/247/152).
- The static entities carry their positions and the entity links their names;
  they are parsed but not exported yet. Weenies are read to reach the end of the
  record. This is the base for the map markers (landblock generators), the
  remaining piece before `build_vorkommen.py` and `tools/build_kartenebenen.py`
  can leave Companion's marker files.

## Landmark detections (`catalogue-details-<language>.json`)

A quest or deed objective can require a landmark detection (client event 21,
`QuestEvent_LandmarkDID`). `llb/catalogue/build.py` keeps them per objective
step as `detections` (`[condition position, landmark id]`) with `conditions`
and `required`; `format.steps_to_json` passes them to the detail file, and the
site's `write_landmark_map_shards` builds its progress shards from them instead
of reading `quests.xml`/`deeds.xml`.

- 893 objectives carry detections, 2,443 in total over 1,793 landmarks — the
  same count as the lore files. Eight landmarks differ in the condition
  position (the client's condition order shifts one step there); the goal
  position used for character progress comes from the same catalogue, so page
  and shard agree.

## Virtues (`virtues.json`)

The reward tables name the virtue a quest or deed grants (`rewards.json`,
`virtues`). `llb.catalogue.virtues` turns the 20 entries into records: decimal
id as the edge target, name in DE/EN/FR, client line-break markup cleaned
(`Einfühlungs-&#10; vermögen` -> `Einfühlungs-vermögen`). The virtue map's
property id joins each virtue to its trait record (`virtue_property_id` on
`traits.json`, written from `Trait_Virtue_Rank_PropertyName`), adding
`trait_id`, `description`, `max_rank`, `min_level` and `icon` to all 20.

## Landmarks (`landmarks.json`)

`llb/catalogue/landmarks.py` joins the client's landmark records and location
targets from the DAT export, the position export and the catalogue's map table.
Ported from the website's `tools/build_landmarken.py`, with the same rules:

- World position first; a landmark the world layer does not carry uses its
  first non-instance placement, and only a map that holds *every* recorded point
  may carry the pin.
- The most detailed map of the landmark's game region wins.
- The landblock resolver marks rooms and dungeons: a point whose block is an
  interior keeps its coordinates but no world map, whatever frame it falls into.
- `targets` lists the quests and deeds that lead there, from `locations.json`.
- `placements` keeps every recorded non-instance placement (6,000 rows over
  2,761 landmarks) with layer, region, instance, cell, block and map
  coordinates; the old single-pin fields stay unchanged.

2,809 landmarks, 2,761 with placements (6,000), 2,505 with a map, 1,874 with a
target, 48 without a place.

**`MapNote_Discoverable` is an enum identity, not a boolean.** The property is
an Enum Mapper (587202671, exported as `MapNoteDiscoverable` in
`enums/enum-names.json`): 2,657 literal entries, `0 Invalid`, 2,654
`Discoverable_lm_*` keys on codes 1–2677 (with gaps), `4095 LastValid_MapNote`
and `4096 NumElements`. Of the 2,809 landmarks, 2,807 carry the property:
2,473 distinct nonzero codes all resolve to a `Discoverable_lm_*` key (for
example 1789 = `Discoverable_lm_breeland_wildwoods_switchstate_fields_west`),
334 carry `0` and two omit it. The same codes appear in the client's map-note
table (`0x0E000006`, 13,705 rows: 2,455 rows / 2,286 distinct nonzero values,
including 5 codes no landmark carries), which Companion's `MapNotesLoader`
reads as `discoverableMapNoteIndex`; its `MarkerClassifier` comment shows the
same 1789 → `Discoverable_lm_breeland_wildwoods_switchstate_fields_west`. The
client has no separate boolean "discoverable" flag on landmarks, and the Red
Book flag is not used as a substitute. `landmarks.json` therefore publishes on
the 2,473 landmarks with a nonzero code the raw `map_note_discoverable` code
and its `map_note_discoverable_key`; 0 and absent stay out, and no boolean
`discoverable` field exists.

## Milestones and hunter camp sites (`milestones.json`)

```sh
python3 exporters/export_milestones.py \
    --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
    --inventory ../lotro-data/full-dat-en-de-fr-2026-12-08/inventory.tsv \
    --output ../lotro-data/milestones-raw.json
python3 -m llb.catalogue.all --output ~/.cache/llb-catalogue
```

Class 804 holds both kinds. The catalogue keeps one entry per game ID with its
DE/EN/FR name and the original `Milestone_TravelLink`: `3` is a `milestone`,
`12` is a `camp_site`, and other values remain `unknown`.

The positions come from `export_positions.py` and retain the world region,
instance, cell, map coordinates and content layer (`0` means world). Identical
coordinates in different layers remain separate. `landblock-areas.json` gives the
area ID where the client has a block assignment; unmapped positions are retained
without an `area_id`. Generate the inventory, positions and landblocks from the
same client version.

On the 08.12.2026 client, 18 IDs give 351 milestone and 129 camp site positions,
including 92 layer-specific positions.

## Geo areas (`geo-areas.json`)

The client's area records carry the whole hierarchy: regions (class 180,
`Area_RegionID`), territories (692, `Area_Region`), areas (690,
`Area_Territory`) and rooms (691, `Dungeon_Name`, `Dungeon_MapData`).
`llb.catalogue.geo_areas` writes them with their DE/EN/FR names; the client
escapes line breaks in room names (`Name\nSubtitle`), stored as a real line.

- 5 regions, 86 territories, 679 areas and 1,324 rooms.
- Territories and areas match `geoAreas.xml` in id, parent and name; the rooms
  match `dungeons.xml` in name (test). Two regions of the lore file (3 and 14)
  have no record in this client build.
- The room's basemap is one indirection deeper (`Dungeon_MapData` ->
  `UI_Map_GameMap` -> `UI_Map_MapImage`) and stays with the interior maps.

## Areas and the area tree (`areas.json`, `catalogue.json`)

The client's area export holds 5 regions (180), 86 territories (692, 82
distinct names: two territories are both called "Angmar", Ered Luin, Western
Gondor and Eastern Gondor each repeat) and 679 class-690 area rows (606
distinct English names; 52 names occur more than once over 73 extra rows).
`geo-areas.json` remains the raw neutral input of `llb.catalogue.geo_areas`.
The published catalogue has two views of the same source:

- `areas.json` (`llb.catalogue.areas`) keeps all 679 client rows keyed by
  8-digit uppercase client id, with localized `name` (DE/EN/FR, trimmed from
  `Area_Name`, fallback title), `territory` id, `region` id, `icon`
  (`Area_Icon`), resolved `zone` (`zone:<our zone>` or null), `tree_key`
  (`area:...`, or a zone key for a self-merged row, or null), and `status`:
  - `assigned` (611): canonical row of a client area; 602 map to an area node
    and 9 are named exactly like their zone and merge into the zone node
    (`merged_into` is the zone key; 9 zones, 13 rows including duplicates).
  - `duplicate` (53): another client row with the same zone and English name;
    `duplicate_of` names the canonical client id (lowest 8-digit hex id in the
    group). 49 duplicate rows merge into area nodes, 4 into zone nodes. The
    canonical row's icon is the node icon; a duplicate row keeps its own
    client icon.
  - `hidden` (15): name-classified test/placeholder rows (see below), with
    `hidden: true` and `hidden_reason`; 8 of them (Bree-land, Forochel, The
    North Downs, Angmar) also appear as hidden area-tree nodes, 7 (Seamia
    East/West, five Hithaeglir TBD rows) have no zone and no tree node.
  The complete counts are in the file's `counts` (regions 5, territories 86 /
  82 names, areas 679 / 606 names, 611 assigned, 53 duplicate, 15 hidden,
  672 rows with a tree key, 7 unmapped hidden).
- `catalogue.json`'s `area_tree` keeps the visible order of 8 regions and 78
  zones (the previous 78 zone keys; `Hithaeglir` has only placeholder rows and
  `Rohan - Wildermore` is empty, so neither is a visible zone). The third level
  is complete: 638 area nodes = 602 visible client areas under the zone named
  by their client territory's English name + 8 hidden client nodes + 28
  existing special category names that have no exact client counterpart
  (`March on Gundabad`, `Circle of Death` ...). Self-named client areas
  (`Agarnaith`, `Eastfold`, `Elderslade`, `Erebor`, `Lhingris`, `Lossarnach`,
  `Ringló Vale`, `Sûg Nidar, the Fearwater`, `Westfold`) merge into their zone
  node instead of repeating the name. Every client-derived node carries sorted
  uppercase `client_ids`; nodes with a nonzero client `Area_Icon` carry `icon`.
  Hidden client nodes carry `hidden: true` and `hidden_reason`.

Client territory -> zone mapping is the exact English territory name
(`zone:<name>`): all 78 visible zones match a client territory. The four
other client territory names are `Seamia` (2 test rows), `Hithaeglir` (5
placeholder rows), `Unassigned` (0 rows) and `Rohan - Wildermore` (0 rows).
Hidden rules (name-based; the client records carry no hidden flag):

- `test`: `Test`, `Mount Test Area`, `Skirmish-ville` /
  `Scharmützel-Fertigkeiten:`, `Eyes and Guard Tavern`, `Seamia East`,
  `Seamia West` (6 rows);
- `placeholder`: `Unexplored Territory` / `Unerforschtes Gebiet`,
  `NAME_ME - ...`, `TBD - ...`, `the shadows...` / `die Schatten ...` (9 rows).

Hidden and duplicate rows stay in `areas.json`, so not a single client row is
silently dropped; `tests/test_areas.py` checks all 679 ids, status counts, tree
keys and client ids, and `tests/test_area_migration.py` checks the tree shape,
aliases, paths, structure and edges.

### Area tree migration (2026-12-15, schema 2)

`place` and the structure builder resolve a client area by its client
territory (the 78 exact zone names), not by an old category prefix. Legacy
category prefixes found in the 2026-12-15 build now follow the client area to
its real zone: e.g. `Central Gondor: Dor-en-Ernil` -> `Belfalas & Dor-en-Ernil`
/Dor-en-Ernil, `Wildermore: Balewood` -> Fangorn/Balewood, `Far Anórien:
Beacon Hills` -> Anórien/Beacon Hills, `Old Anórien: Talath Anor` ->
Anórien/Talath Anor, `Eastern Gondor: Upper Lebennin` -> Lebennin/Upper
Lebennin and the six `King's Gondor: ...` categories to the client's
`... (King's Gondor)` area in its client zone. Spelling variants follow the
client English name (`Beorning-lands` -> `Beorninglands`, `Fallows` ->
`The Fallows`, `Rath Dúath` -> `Rath Duath`, five Umbar-môkh names with
`The` capitalised). Multi-zone client areas are present under every client
territory's zone (`Edoras` in Eastfold and Rohan - Westemnet, `Rhosgobel` in
Mirkwood and The Vales of Anduin, `Torech Ungol` in Mordor and Imlad Morgul,
`Dagorlad` in The Wastes and Anórien (After Battle), `Emyn Duir` in Mordor and
Mordor Besieged, `Cirith Ungol` in Imlad Morgul/Mordor/Old Anórien, `Minas
Tirith` in Anórien/Far Anórien/Old Anórien). The two Azanulbizar area nodes
lost their wrong `zone:Tales of Yore` parent and now sit under
`zone:Tales of Yore: Azanulbizar`.

The 21 removed legacy keys are mapped in `catalogue.json`'s `area_aliases`:
the 13 old multiple assignments/category-only placements plus 8 spelling
variants (`Wildermore:Fallows`, `Beorning-lands`, `Rath Dúath` and five Umbar-môkh names). In total 527 quests and 12
deeds changed `path`/`regions`/`zones`/`areas` (moves plus the canonical
spelling); `located_in` edges use the canonical keys. Thematic branches
(`theme:festival`, `theme:epic`, instances, missions, class, origin, craft
and the remaining `theme:other` place resolution) are unchanged.

## Disenchanting (`disenchantments.json`)

Every item record can carry `Item_Disenchant_Component_Result` with
`Item_Disenchant_Value`, or a trophy list. `exporters/export_disenchantments.py`
reads the item classes and keeps exactly those three properties plus the name;
`llb.catalogue.disenchantments` writes one entry per item with the result item,
its localized name (from `items-meta.json`), the quantity or the trophy list.

- 27,356 items carry disenchant data; all 27,333 rows of Companion's
  `disenchantments.xml` match in result, quantity and name (992 trophy lists
  included). 23 items are newer in the client and listed in the test.

## Landblock areas (`landblock-areas.json`)

The client stores one block map per (region, blockX, blockY) in
`client_map_<region>.dat` under `0x80100000 + region*0x10000 + blockX*0x100 +
blockY`. A block map lists keys into a per-region property descriptor
(`0x18000000`, `0x18000014`, `0x18000015`, `0x1800001A`, `0x1800001E`); the
descriptor's `Area_DID` entry (block map key `0x1000000D`) gives one area per
index. **The index is 16 bits**, not 8: a one-byte read shifts every following
pair and loses the areas at high indices.

- 455,175 blocks in 7 regions (1–6, 14) in about 9 s.
- **All 51,020 blocks of Companion's `landblocks.xml` carry the same area**
  (`tests/test_landblocks.py`). The table also has 404,155 blocks the lore file
  lacks — it only lists blocks with cell data.
- The one conspicuous case: block 1/148/243 names "Hobbiton-Bywater" in the
  client's map archive (surrounded by unexplored blocks) where the lore table
  says "Ephel Angren" (`tests/test_landblocks.py`).

## Travel (`travel.json`)

`exporters/export_travels.py` reads the travel nodes (class 1508), destinations
(1499), routes (1505), route actions (1501/1502/1506) and the travel NPCs
(1724 with `TravelWebWC`) in three passes and writes `travel-raw.json`.
`llb.catalogue.travel` builds the network and joins the NPC positions from the
client's position dump.

- Destinations carry the localized display name and `TravelDestinationIsSwiftTravel`.
- A node names its home destination and every place it serves; the routes it
  sells come from `TravelDestinationRecordArray` with their cost (one route can
  be sold by several nodes at different prices, so the prices stay per node).
- A route carries destination, name, mode (horse/boat/goat/…), the number of
  segments, `Usage_MinLevel`, `Usage_QuestRequirements` (id and status) and
  `Usage_RequiredFaction` (id and tier).
- 790 destinations, 433 nodes, 5,319 routes and 449 NPCs; 431 counters stand at
  a travel pad with its position and the area of that landblock. All values
  match Companion's `travels.xml`; the route duration is not exported — the
  client stores it on the hop actions, and only one record carries it
  (`tests/test_travel.py`). Each route also carries `swift` and `paper_items`
  from its destination's `TravelDestinationIsSwiftTravel` and
  `TravelDestinationAllowPaperItems` flags.
- Each route in `routes` carries `sold_by` (sorted node ids that list the route
  in `TravelDestinationRecordArray`) and, where those nodes have travel NPCs,
  `masters` (sorted travel-NPC ids whose `TravelWebWC` is one of those nodes).
  The references stay ids; node costs and NPC names/positions are not copied.
  The copies inside `nodes[].routes` stay without these back-links. 58 routes
  are sold by more than one node; 5,301 routes have at least one master and 18
  are sold only by the 10 nodes without a travel NPC.

## Factions (`factions.json`)

`exporters/export_factions.py` reads the 114 records of the faction class (1889
in the inventory) with name, description, tier range and the reputation
advancement table. The table is a WState object graph (class 849) and is read
**without** the properties offset: the record at `id + 0x09000000` only holds
the self-reference, the graph itself sits at the bare id.

- `llb.catalogue.factions` writes one `required_reputation` per tier, between
  `Reputation_LowestTier` and `Reputation_HighestTier` (or 1…table length when
  both are 0, as Companion does).
- All 108 factions of `factions.xml` match tier for tier; six more are in the
  client (admin/TBD factions Companion filters) (`tests/test_factions.py`).

## Titles (`titles.json`)

`exporters/export_titles.py` reads the 3,146 records of the client's title class
(1470 in the inventory): the title string, category, description, exclusion
group, priority and icon. `llb.catalogue.titles` keeps the template, computes
`placement` (`before` for static text before the name block, `after` otherwise;
23 before and 3,129 after among the 3,153 records) and renders the client
template.

- The client stores a title as `${RANK}${NAME}${SURNAME}, …` and fills rank,
  name and surname at runtime. `render_option` turns every `${TAG:a|b[C]|c}`
  into `a / b / c` (the display shows every choice, as Companion does), the
  rank block is dropped, display marks `[X]` are removed and a leading mark
  keeps its space (`* Maître …`).
- `category` is the English client category (`TitleCategory`, 587202682); the
  site maps it to its own kind words.
- All 3,146 titles match Companion's `titles.xml` in name, category and icon;
  the description in `titles.xml` is the raw string key there and is rendered
  here instead (`tests/test_titles.py`).

## Mobs (`mobs.json`)

`exporters/export_mobs.py` reads the 20,838 records of the client's mob class
(1723 in the inventory) and keeps the classification fields, the name and the
loot lists. `llb.catalogue.mobs` turns `Agent_Genus` (a flag mask, bit n is
entry code n) into the genus code list, strips the `[...]` display marks from
the names and keeps a loot list only when `loot-tables.json` has the table, as
Companion's mob loader does.

- Fields: `name` (DE/EN/FR), `genus`, `species`, `sub_species` (only when
  `Agent_ShowSubspecies` is set), `division`, `alignment`, `class`,
  `class_filter` and `loot` (barter/reputation/treasure/trophy list,
  `generates_trophy`, `remote_lootable`). The catalogue adds localized enum
  labels (`genus_labels`, `species_label`, `sub_species_label`,
  `alignment_label`, `class_label`, `class_filter_label`), `gender` from the
  English name's grammar tag, `trophies` from `LootGen_GeneratesTrophies`, and
  `faction` (`Reputation_PositiveFaction`, read by `export_mobs.py`, resolved
  against `factions.json`; 746 mobs state one).
- All 20,838 records are present. Companion's `mobs.xml` of 2026-11-01 carries
  20,835: the client added seven creatures (two Brockhounds, a Shadow of
  Nûlbanath, two Doves of Courtly Splendour, a Hedgehog, a Reindeer) and
  removed four (Brorda, Haereldir, Wynflad and Bhôd-buri-Mêj of division 181).
  Of the 20,831 records both sides share, 20,792 match field by field; 39 the
  client re-classified after the lore file was generated (15 filter 2→6,
  11 class, 8 genus, 8 species, 5 sub-species, 4 names, one loot flag) and are
  listed in `tests/test_mobs.py`.
- The creature enums (Genus, Species, SubSpecies, Alignment,
  ClassificationFilter) are part of `enums/enum-names.json`; the client texts
  keep their marks there, consumers strip them like the labels do.
- `areas` is a convenience list of the mob's distinct placement `area_id`s
  resolved to localized names from `geo-areas.json`: 17,800 mobs with places
  carry it (23,031 distinct mob/area links); the 5 mobs whose placement has no
  landblock area stay without `areas`, as do unplaced mobs. The `places`
  records keep their raw `area_id`.
- `quests` and `deeds` are convenience lists derived from the catalogue's
  `targets` edges, not a second target rule. `llb.catalogue.mobs` still runs
  before `catalogue` (which checks every creature target against `mobs.json`);
  a small post-catalogue stage `llb.catalogue.mob_targets` (`mob-targets`)
  then reads `edges-en.json` (`kind: targets`; the locale files carry the same
  id rows) and adds sorted `quests` and `deeds` id lists to the targeted mobs.
  No objective is re-read and no edge rule is duplicated; the edge files remain
  the source for objective index and unresolved creatures. Only visible
  entries reach the edges and therefore these lists. The run adds 3,480 target
  links (3,130 quest, 350 deed) over 3,091 mobs: 2,894 with `quests`, 341 with
  `deeds`; a mob without targets keeps both fields absent.

## Warbands (`warbands.json`)

The client has no warband object. The class library (`0x56000000`, 2,130 class
definitions) names its attributes by hash only; the named property list is the
master property registry (`0x34000000`, 27,717 names) and it holds no `Warband`
property beyond the epic-battle prototypes
(`BigBattles_Prototype_Warband_Dunlending_Count`, `_IIDs`, `_Designation` and
seven more, which belong to Helm's Deep big battles) and one quest variable
(`WE_wildermore_endgame_warbands`). The map-note enum has a `Warband` type (26),
but none of the 13,705 map notes in `client_general.dat` carries that bit, so
the map note gives no placement either. The only "Generator - Warband" record
in the export is one generic spawn template, not a per-warband placement.

What the client does state is one quest per warband: its title is
"Warband: <name>", "Kampfgruppe: <name>" and "Troupe de guerre : <name>" in the
three languages (all three prefixes present in all 97 quests), and the quest's
kill objective names the leader creature with `QuestEvent_MonsterDID`. The
warband deeds count exactly these quests through `QuestEvent_QuestComplete`.
The English prefix is also what the built quest rows mark as
`warband_candidate`. That name is a text marker, not a client flag, and the
file's `sources` and this section say so.

- 97 warband quests on 84 leader creatures; 13 leaders carry two quests (the
  base quest and Wildermore's "Warband II", both at the same level), so the file
  has 84 rows keyed by the leader's client record id. `counts.quests` is 97.
- Roving Threats are a separate family: 62 quests titled "Roving Threat: ..."
  and their own deeds. They are not part of this file, even though both are
  landscape group encounters with a named leader.
- A warband leader is an ordinary mob; `mobs.json` holds the same 84 records
  unchanged. The row points at them (`also_in_mobs: 84`) and no creature is
  copied or removed.
- Fields, all from client records: `name` (leader, DE/EN/FR, from `mobs.json`),
  `title` and `description` (the quest, cleaned), `level`
  (`Quest_ChallengeLevel`), `path` (the built quest row's keys), `area` (the
  deepest key of the area tree: 67 rows resolve an `area:`, 17 a `zone:`),
  `places` (the leader's positions from `positions.jsonl` through
  `mobs.json`), `quests`, `deeds`, `group` (`Quest_IsRaidQuest`,
  `Quest_IsFellowshipRecommended`, `Quest_IsSmallFellowshipRecommended`),
  `repeatable` (`Quest_MaxTimesCompletable = -1`), `daily_reset`
  (`Quest_IsDailyGlobalReset`), `retry_seconds` (`Quest_SecondsUntilRetry`,
  the shortest of the warband's quests), `min_level` and `mutually_exclusive`
  (from the built quest rows), `reputation` (`Quest_PositiveFaction`, with the
  faction name from `factions.json`) and `loot` (the quest treasure table named
  by `Quest_QuestTreasureDID`, resolved through `rewards.json`, each row's item
  named from `items.json`).
- Fill over the 84 rows: name, title, description, level, path, area, places
  and loot 84; reputation 80; group 66; daily reset 54; deeds 44; a retry of
  3,600 s (one hour) for 13. No row lacks a name in DE, EN or FR.
- The client states no time window, no member count and no spawn condition for
  a warband beyond its quest's reset state, so those keys do not exist. The
  leader's positions are the client's recorded placements, not a patrol path.

`llb.catalogue.warbands` reads `quests.json` and `deeds.json` from the dated
export, `catalogue.json` (paths, areas, levels, exclusions), `mobs.json` (leader
name and places), `rewards.json`, `items.json` and `factions.json` of the same
build, and writes `warbands.json`; it runs after `mobs` in `all.py`.

## Instance loot (`instance-loots.json`)

A chest points at a custom skirmish loot table
(`LootGen_CustomSkirmishLootLookupTable`, exported as `customSkirmishLootTableId`
in `containers.json`). `exporters/export_instance_loots.py` reads the seven
records of class 2729, their lookup entries and the match parameter sets;
`catalogue/instance_loots.py` writes the tables a container references — the
five the Companion dump carries — grouped by instance with the rows in table
order.

- A row is `trophyListId` plus `minDifficulty`/`maxDifficulty`,
  `minGroupSize`/`maxGroupSize` and `minLevel`/`maxLevel`.
- All 5,099 rows of 63 instances match Companion's `instanceLoots.xml` in
  values and order (`tests/test_instance_loots.py`).
- The instance name is not exported: the site builder reads it from its own
  instance catalogue.

## Instance finder (`instances.json`, `instance-edges.json`)

`exporters/export_instance_finder.py` reads inventory classes 2606
(`WorldJoinControl`) and 1368/2651 (`PrivateEncounterTemplate`) with the Python
DAT backend. It resolves the finder's enum tables locally, without adding them
to `enums/enum-names.json`: 587203408 (`WJEncounterCategory`),
587203337 (`WJEncounterType`) and 587203537 (`WJInstanceGroup`). Enum string
records are rendered through `TextContext` in DE/EN/FR.

The control record's `WorldJoin_AvailablePETemplates_Array` supplies regular
finder entries. `WorldJoinControl_InstanceGroups` adds epic-battle entries and
their group labels; ids are joined to private encounter templates and templates
are emitted once. Missing records, localized names or enum labels fail the
export. `llb.catalogue.instances` writes localized names and labels, group
sizes, player limit, level range and difficulty values in `instances.json`.
`instance-edges.json` contains one `part_of` edge per instance to its encounter
category (cluster id is the category code as text), with empty attributes and
source `wj`.

The same template records give the fields the instance page needs:
`PrivateEncounterTemplate_InstanceQuest` (`quest`),
`_QuestToBestow_Array` (`quests`), `_Description` (`description`, client markup
kept) and `_LengthDefault` (`duration_minutes`, non-positive values dropped).
`llb.catalogue.instances` adds the area `path` of the instance quest from the
build's `catalogue.json`, so the page can name the landscape without a second
lookup. 25 of 167 instances have an `InstanceQuest`, 147 a duration.

Against the website's Java-built `daten/instanzen.json`, 166 of 167 instances
are field-identical; `70075AB1` carries a newer German description string in the
client ("der Schwarze Dorn" instead of "die Festung des Schwarzen Dorns").

Finder entry 7002C452 (“Muckle: Moria”) has no
`WorldJoin_EncounterCategory`; it remains in `instances.json` with an empty
cluster and `cluster_missing: true`, and has no `part_of` edge.

## Missions (`missions.json`)

`exporters/export_missions.py` reads class 2651 (`PrivateEncounterTemplate`) and
class 1368 with the Python backend and splits the records by
`PrivateEncounterTemplate_EncounterType`. Only `1` is a mission. In the
09.12.2026 client the class holds 586 records: 415 missions, 170 instance-finder
templates and one prototype (`Skirmish: Prototype`). `instances.json` selects
167 finder entries, 166 of them from this class and one (`Muckle: Moria`) from
class 1368. None of the 993 class-1368 records carries the `EncounterType` field.
The name is not the discriminator; three test records ("DNT TEST MISSION",
"Instance: Mission Quest Test") carry `EncounterType = 1` while the finder
templates do not.

A mission record has no fixed level: `Skirmish_Template_MinLevelScale` and
`_MaxLevelScale` give the band it scales to (20–160 for 414 records, 50–130 for
the test record), `Skirmish_Template_GroupSizeArray` (always `[1, 2]`),
`_MaxPlayers` (always 2), `_DifficultyTierArray` (always `[1]`) and
`Quest_IsDelvingEligible`. There is no quest giver, no duration, no completion
reward and no repeat counter on the template; those come, where the client has
them, from the linked `PrivateEncounterTemplate_InstanceQuest` record:
`Quest_MaxTimesCompletable = -1` (224), `Quest_IsDailyGlobalReset` (29), a
`DefaultPermissionBlobStruct` (16, level gate only) and `Quest_LootTable`
(21 missions, 34 rows, 28 distinct items, all in `items.json`).

`llb.catalogue.missions` writes `missions.json`: id (client id), localized name
and description, `quest`, the linked quest's `path` keys, the resolved `area`
(zone key plus labels) when the zone is a real landscape in the area tree,
`levels`, `max_players`, `group_sizes`, `difficulty_tiers`,
`delving_eligible`, `requires`, `repeatable`/`max_times`, `daily_reset` and the
resolved `loot` rows. 303 of 415 missions resolve a landscape; the other 112
carry the client's synthetic `@missions`/`@themeOther` grouping and get no
`area`. A missing field is absent, never 0 or "unknown".

## Encounter templates (`encounters-raw.json`, `encounters.json`)

`exporters/export_encounters.py` reads every client record of classes 2651 and
1368 (`PrivateEncounterTemplate`) from the same inventory as the mission
export: 1,579 records in total (586 class 2651, 993 class 1368). The raw file
keeps each record whole, keyed by client id, with its `class_index` and all
properties. It also stores the two WorldJoin enum tables the export resolves
from the client exactly like `export_instance_finder.py`: 587203408
(`WJEncounterCategory`, 38 codes) and 587203337 (`WJEncounterType`, 4 codes),
rendered in DE/EN/FR. No third-party list or Red Book entry is used.

`llb.catalogue.encounters` writes `encounters.json` with all 1,579 templates
keyed by client id and classifies them by the client's own fields:

| `kind` | Rule | Count |
|---|---|---|
| `mission` | class 2651 and `PrivateEncounterTemplate_EncounterType == 1` | 415 |
| `finder_instance` | `WorldJoin_EncounterCategory` or `WorldJoin_EncounterType` present (170 class 2651 + 3 class 1368) | 173 |
| `prototype` | class 2651 without either field (`Skirmish: Prototype`, `70019448`) | 1 |
| `private_instance` | class 1368 without WorldJoin fields | 990 |

The split is deliberately wider than either existing entity:
`missions.json` is exactly the 415 `mission` records (same ids, 414 linked
quests); `instances.json` is the 167 entries selected by `WorldJoinControl`
(166 from class 2651 and `Muckle: Moria` `7002C452` from class 1368), all
contained in this file, while 6 further finder-field templates are not in the
finder control (including the category-0 `Helm's Deep Prototype - Render`).
The remaining class-1368 private instance templates back the quest instances
("Instance: …", "Private Instance: …", "Public Instance: …") and are not in
`instances.json`. Neither existing file is changed by this entity.

Fields read from the template records (a missing property writes nothing):

* `name` and `description` in DE/EN/FR (`..._Name`, `..._Description`, cleaned
  with `clean_name`; markup markers become the language's quotes). All 1,579
  have a three-language name; 1,575 have a description (four class-1368
  records carry `null` texts and have no `description` key).
* `encounter_type` (`..._EncounterType`: 1 on the 415 missions).
* `type`/`type_label` (`WorldJoin_EncounterType` via `WJEncounterType`: 172
  records, codes 3 Skirmish, 4 Classic and 6 Team) and
  `cluster_id`/`cluster` (`WorldJoin_EncounterCategory` via
  `WJEncounterCategory`: 169 records; code 0 is a real code and keeps the
  client's `Undef` label, e.g. on `700355EA`).
* `group_sizes` (`Skirmish_Template_GroupSizeArray`, 589 records),
  `max_players` (`PrivateEncounterTemplate_MaxPlayers`, 1,539), `levels`
  (`Skirmish_Template_MinLevelScale`/`_MaxLevelScale`, 587) and
  `difficulty_tiers` (`Skirmish_Template_DifficultyTierArray`, 589).
* Linked quests as 8-digit hex ids: `quest` (`..._InstanceQuest`, 1,277),
  `quests` (`..._QuestToBestow_Array`, 205), `featured_instance`
  (`..._FeaturedInstance_Cap_Quest` / `..._NonCap_Quest`, 46 pairs),
  `associated_quests` (`..._AssociatedQuest_List`, 1), `random_bestowal_quests`
  (`..._RandomBestowalQuests_Array`, 19 records with groups of quest ids and
  the client's `NumQuestsToBestow` count) and `epic_quest` (`..._EpicQuestInfo`,
  5 records with quest and objective index).
* `duration_minutes` (`..._LengthDefault`, positive values only: 148 records;
  the 21 records with `-1` stay absent), `delving_eligible`
  (`Quest_IsDelvingEligible`, 414 mission records: 231 true, 183 false),
  `content_layer` (all 1,579), `milestone` (`..._InstanceMilestone`, 765) and
  `public_instance` (`..._PublicInstance == 1`, 72).
* `hidden`/`hidden_reason`: a template is hidden when its linked
  `..._InstanceQuest` is a hidden row in the build's `catalogue.json` (the
  catalogue's reason wins, exactly as in `missions.json`), otherwise when its
  localized name carries a test marker (`DNT`, `TBD`, `TEST`, `Test`,
  `PVMP_TEST`, `Quest Test`) or `Prototype`, or its description carries
  `DNT`/`TBD`. Test markers give `reason = test`; names with `Prototype` give
  `prototype`. On the 09.12.2026 client that marks 11 templates (3 `filtered`,
  1 `placeholder`, 1 `prototype`, 6 `test`), including the two DNT TEST
  MISSION records, `Instance: Mission Quest Test`, `PVMP_TEST: Arena`,
  `Private Instance: Test`, `Instance: DNT`, `Instance: Flight of the TBD`,
  `Instance: Khâshap's Assembly` (description DNT) and the two prototype
  templates. `missions.json` keeps its own 3 hidden missions; the encounter
  flags are a superset per template, not a change to missions.

Internal runtime data (teleportation scene and position, contained landblocks,
VO ids, permission blobs, award tables, event control DIDs, sky overrides and
similar client plumbing) stays in the raw file and is not copied into the
neutral entity. No duration, delving flag, quest link or label is filled with a
placeholder when the client omits it.

## Effects (`effects.json`)

`export_effects.py` collects the effect ids that item sets (`sets-raw.jsonl`)
and traits (`traits-raw.json`) reference and dumps those client records;
`catalogue/effects.py` keeps id, localized name and icon, plus the description
override when present. Names keep the client's marks (`Apprentice Riding[v]`):
the lore labels carry them too, so the effect entity stays faithful. 1,226 effects, covering all 375 distinct set effects and
217 trait effects; the English names match `sets.xml` and `traits.xml` (only
`&amp;` escapes differ). A full effect entity (duration, stats, visuals) is a
later stage.

## Item metadata (`items-meta.json`)

`export_item_meta.py` dumps every record of the 17 item classes (152,100 items,
589 MB of full property sets). `catalogue/item_meta.py` rebuilds the fields of
`items.xml`; the lookup tables (quality/damage/sturdiness keys, weapon and
armour codes, slot masks, class keys including monster classes, essence class
codes, socket type letters) live in `item_tables.json` with Apache 2.0
provenance.

| Field | Rule |
|---|---|
| `name` | `Name` per language, `[...]` marks removed; an empty name is kept |
| `class` | `Item_Class`, remapped for essences/traceries (`235xxxx`) |
| `category` | weapon/armour/legendary 1 and 2/essence/carry-all chain of `buildItem` |
| `quality`, `damage_type`, `sturdiness` | client enum codes -> Companion keys |
| `item_level` | `Item_Level`, raised to `ItemMunging_MinMungeLevel` through the override progression |
| `min_level`/`max_level` | `Usage_MinLevel`/`Usage_MaxLevel` |
| `slot`, `equipment_category` | allowed-slot bit set, equipment category bit position |
| `weapon_type`, `armour_type` | equipment category code through the Companion tables |
| `binding`, `unique`, `durability` | `Inventory_Bind*`, `Inventory_Unique`, `Item_MaxStructurePoints` |
| `icon` | image-background-shadow-underlay, duplicate shadow/underlay dropped |
| `dps`, `min_damage`, `max_damage` | `Combat_BaseDPS` and `Combat_Damage * (1 - variance)` |
| `required_class`, `required_profession` | `Usage_RequiredClassList`, `Usage_RequiredCraft*` |
| `required_effect`, `required_faction`, `required_glory_rank`, `required_trait` | `Usage_*` as in `RequirementsLoadingUtils` |
| `damage_type_code` | `Combat_DamageType` as the client code (the symbolic key stays in `damage_type`) |
| `essence_slots`, `scaling`, `tier` | essence slot setup string, munging presence, overlay tier |
| `scaling_spec` | `ItemMunging_*` as `Munging.toString`: `[property]#[min]-[max][:progression][;limit:chance]` |
| `dps`, `dps_text` | quality/level DPS table (`Combat_DPS_LUT`), the text is the client's float |
| `icon` (fallback) | `CraftRecipe_Field_*Icon` of the producing recipes (166 items) |

`export_item_meta.py` also writes the six DPS tables (`dps-tables.json`) and the
field icon map (`field-icons.json`). `catalogue/item_meta.py` reproduces the
client's 32-bit float arithmetic, so DPS and damage values equal the lore file
digit for digit (`java_float`).

All 152,100 ids match `items.xml`, and every field is equal — including the
full `scaling_spec`, the four further requirements and the damage type — except
a small set where the current client differs from the shipped lore file (96
icons, 82 essence-recipe classes 300 -> 302, 11 legendary socket
configurations, 49 bindings, 6 tiers, 4 minimum levels). The recipe classes are
newer in the client: it names the essence recipes by profession (296…302),
where the lore file still writes the single class 300. `tests/test_item_meta.py`
bounds those. 22 names differ because the client renamed the items after the
lore file was written: the four Yule selection boxes carry the year range
2019-2024, the Têtikir decoration items became Khashkhilar and Wolf-worshipper
names, two Sail/Muster labels swapped, and the legendary coffers name their
collection. Six title grants also lost the client's `Inventory_Unique`: their
record carries no such property at all, only `Inventory_BindToAccount` and
`Inventory_BindOnAcquire`. The export keeps the client's value; the test pins
each pair exactly (`PINNED`), so a further edit on either side fails instead of
passing.

The item search on the site (`build_gegenstandssuche.py`) reads this file plus
`enums/enum-names.json` and `progressions.json`; its `scaling_spec` feeds the
level curve and `damage_type_code` the damage filter. The six socketable item
classes (`2350100` … `2350700`) exist only in Companion, not in the client's
ItemClass table; their names stand in `build_gegenstandssuche.ZUSATZ_KLASSEN`.

`export_items.py` reads only neutral files: `items-meta.json`,
`item-sets.json`, `progressions.json` and `stats.json`. It no longer reads
`items.xml`, `sets.xml`, `stats.xml`, `progressions.xml` or the label
directory, and `--lore` is gone (`tests/test_item_export_neutral.py` pins that
down).

Against the previous lore-driven run the output differs only where the client
is newer or the old parsers lost data:

- 11 items change category (`LEGENDARY_ITEM2` -> `ITEM`, client drift);
- 1,607 items gain stat rows: their curves exist in the client (158 linear
  curves and 4,369 array progressions the lore `progressions.xml` did not
  carry);
- 176 sets gain a bonus stat: the old `<stat name=... scaling=...>` regex
  missed every stat with a description override between the two attributes;
- 15 stat labels lose XML escapes (`&amp;`, `&#10;`) and one German label
  appears that the client added.

Set membership now matches the client including the tracery sets: tracerys
join their set through `Item_PropertySet`, as in `SocketablesManager`.

## Traits and trait trees (`traits.json`, `trait-trees.json`)

Sources: `export_traits.py` dumps the trait records (client inventory classes
1477, 1478, 1483, 1494, 2525, 3438, 3509 -> 3,929 traits), the trait control
record `0x7000025B`, the class 3486 trait trees listed there (17), their
specialisation progressions, the property names of the virtue rank properties
(`PropertyNamesExport.java`) and the virtue map of the control record
(`TraitVirtuesExport.java`). The enum labels (TraitTreeType,
TraitTreeBranchType, TraitGroup, TraitTreeCell) come from `export_enums.py`.

`catalogue/traits.py` applies the loader rules of LOTRO Companion: `[...]`
marks are removed from names, a zero icon/overlay/progression counts as absent,
`Trait_Virtue_Maximum_Rank` > 1 becomes `tiers`, and `tier_property` is only set
for traits in the virtue map. Trait tree branches are enabled except the four
switched-off branch codes (27, 28, 35, 59); branches that only exist through
trait entries keep the default state. The main traits of the nature-28 record
are attached to the class branches with the same code (`trait_tables.json`,
Apache 2.0 provenance).

| Field | Source |
|---|---|
| `name`, `description`, `tooltip` | `Trait_Name`, `Trait_Description`, `Trait_Tooltip` per language |
| `icon`, `static_icon_overlay` | `Trait_Icon`, `Trait_Static_Icon_Overlay` |
| `rank_overlay_progression`, `point_cost_progression` | the matching trait properties |
| `min_level`, `tiers`, `tier_property` | `Trait_Minimum_Level`, `Trait_Virtue_Maximum_Rank`, virtue map + property name |
| `category`, `nature`, `sub_category`, `cosmetic` | `Trait_Category`, `Trait_Nature`, `Trait_Sub_Category`, `Trait_Cosmetic` |
| `groups` | `Trait_Groups` + TraitGroup enum label |
| `skills`, `effects`, `effect_generators` | the trait arrays with ids, ranks and names from `skills.json`/`effects.json` |
| `prerequisites` | `Trait_Prerequisites_Logic` (nested arrays) |

All 3,929 traits match `traits.xml` in every attribute, in the group/skill/
effect lists and in the DE/EN names; descriptions and tooltips match the
localised labels. Two drift cases remain: one German name pair and one French
name where the client text lost a no-break space. All 17 trait trees match
`traitTrees.xml` in type, branch order, codes, names, descriptions, enabled
flags, main traits, progressions, cells and dependencies in all three
languages. `tests/test_traits.py` repeats the comparison.

Skill, effect and stat details of a trait (and the `specialEffect` entries of
its stat provider) stay for the trait entity: the names need the skill and
effect catalogues.

## Item sets (`item-sets.json`)

Sources: the set directory properties at `0x79009869` (read as `70009869`,
because the reader adds the properties offset) and the class 1824 set records;
`export_item_sets.py` then `catalogue/item_sets.py`. The loader filters like
LOTRO Companion: names containing `TBD` and PVP sets (`Set_TraitSet_Class`
213) are dropped (2,226 records -> 2,223).

| Field | Source |
|---|---|
| `id`, `name`, `level`, `required_level`, `max_level` | set id, `Set_Name` per language, `Set_Level*` |
| `description`, `icon` | `Set_Description`, `Set_Icon` |
| `members` | `Set_MemberList`, plus tracerys through `Item_PropertySet` (`SocketablesManager`) |
| `bonuses` | `Set_ActiveCountDataList`: stats, special effects, effects, scripts |

The bonus entries reproduce the client's stat-provider rules
(`DatStatUtils`, `StatUtils.fixStatValue`): operator codes 5/6/7/8 become
SET/SUBSTRACT/ADD/MULTIPLY, constant values are scaled by 100 for percentage
stats and by 60 for ICMR/ICPR/OCMR/OCPR, bit-field stats keep the
`ValueWriter` form `(bit)`, a zero ADD value without modifiers leaves only its
description override (`specialEffect`), and `Mod_DescriptionOverride` keeps
both its label key and the localized texts. The `Set_EffectDataList` entries
reference `effects.json`.

All 2,223 sets match `sets.xml` in names, members, levels and bonuses; six sets
differ only in a description-override marker (client `-` versus an empty key),
where the display text is empty either way (`tests/test_item_sets.py`).

## Stats (`stats.json`)

Source: the client's property metadata list 1879048724 (`StatsExport.java`),
plus the tables that LOTRO Companion's `MainStatsLoader` adds: `StatMappings`,
`PremiumStats.txt`, `PercentageStats.txt`, `StatsLabels_<lang>.properties` and
the 11 custom stats. The tables live in `llb/catalogue/stats_tables.json`
with their Apache 2.0 provenance.

| Field | Source | Stored / derived |
|---|---|---|
| `id` | `PropertyMetaData_Property` | stored |
| `key` | property definition name | stored |
| `names` | `PropertyMetaData_Name` per language (newlines unescaped) | stored |
| `type` | property definition type, mapped to `StatType` | derived |
| `percentage` | `PropertyMetaData_DisplayAsPercentage` + percentage overrides | derived |
| `legacy_key` | `StatMappings` (live branch only) | derived |
| `legacy_name` | `StatsLabels_en` when it differs from the name | derived |
| `index` | position in `PremiumStats.txt` | derived |
| `max_digits_*` | float stat rules in `MainStatsLoader` | derived |

5,303 entries: all 5,302 of `stats.xml` match in id, key, legacy key, legacy
name, type, index and percentage; one stat is newer in the client than in the
lore file. The client split the old combined 268466306 into "The Tempest
Damage" plus the new 268466492 "Reprisal Damage", and 268466338 lost the
"Tactical Exposure" half of its German and French label; every other name and
label matches. `tests/test_stats.py` repeats the comparison.

## Progressions (`progressions.json`)

Source: the client's classes 3918 (`LinearInterpolatingProgression_Array`) and
1389 (`PropertyProgression_Array`); `export_progressions.py` selects both from
the inventory and writes id -> points.

| Field | Source | Stored / derived |
|---|---|---|
| progression id | record id | stored |
| point | `LinearInterpolatingProgression_Key`, `..._Value` | stored |
| point (array) | `PropertyProgression_Array`, start `Progression_MinimumIndexValue` | one x per level |
| `kinds` | which of the two arrays the record carries | `linear` / `array` |

1,748 linear and 4,369 array curves, of which all 1,590 of the old
`progressions.xml` match field by field (the other 158 are additional client
curves). `kinds` matters to the item search: only an array progression is a
level-to-item-level curve, a linear one is no such curve.
`tests/test_progressions.py` repeats the comparison when client, jars and
reference are present.

## Enum labels (`enums/enum-names.json`)

Source: 23 client enum tables, read in Python by `exporters/export_enums.py`;
all installed languages are rendered with the client's string managers:
587202585 (`QuestCategory`), 587202588 (`AccomplishmentUITab`), 587202775
(`MapNoteType`), 587203433 (`TraitTreeType`), 587203489
(`TraitTreeBranchType`), 587203310 (`TraitGroup`), 587203438 (`TraitTreeCell`),
587202663 (`ItemQuality`), 587202600 (`DamageType`), 587202810
(`ItemSturdiness`), 587202614 (`ItemClass`), 587202636 (`EquipmentCategory`),
587202574 (`CharacterClass`, the client's agent class table), 587202586
(`SkillCategory`) and the creature classification 587202570 (`Genus`),
587202571 (`Species`), 587202572 (`SubSpecies`), 587202573 (`Alignment`),
587202575 (`ClassificationFilter`), the title category and exclusion group
587202682 (`TitleCategory`) and 587202883 (`TitleExclusionGroup`), the landmark
discoverable map-note enum 587202671 (`MapNoteDiscoverable`, 2,657 literal
`Discoverable_lm_*`/sentinel keys) and the bird type enum 587203737
(`HobbyBirdType`, 475 literal identifiers). The last two have no localized
string tables; their literal names are written to all three language slots.

| Field | Source | Stored / derived |
|---|---|---|
| enum key | enum table key | stored |
| language name | `StringInfo` render per language | stored (client strings) |

Verified 15.12.2026: the CLI reproduces `lotro-data/enums/enum-names.json`
byte-identically; `tests/test_enums.py` repeats the check when the client is
present.

## Item (`items.json`)

Source: `items-2026-11-08/items.json` of the DAT export (the `export_items.py`
stage), read by `llb.catalogue.items`.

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
| `value` | `val` (`Item_Value`) | stored |
| `icon_background` | `icb` (`Icon_Layer_BackgroundDID`) | stored when nonzero |
| `icon_shadow` | `ics` (`Icon_Layer_ShadowDID`) | stored when nonzero |
| `icon_underlay` | `icu` (`Icon_Layer_UnderlayDID`) | stored when nonzero |
| `item_class` | `iclass` (`Item_Class`) | stored |
| `item_class_label` | `ItemClass` enum | localized label, added by the catalogue stage |

The script renames keys and keeps every value; `tests/test_items.py` proves a
lossless round trip over all items. Of 152,259 items in `items-2026-12-09`,
152,232 carry `Item_Class` and all of those resolve in the `ItemClass` enum;
the remaining 27 have no `Item_Class` property in the client record (e.g.
experience disablers, tracking talismans, Gorgoroth guild components, relics
and gift items), so the missing label is a missing client code, not a mapping
gap in the catalogue.

### Recipe (`recipes.json`)

Source: `rezepte-2026-12-09/recipes.json`, read by `llb.catalogue.recipes`. The
export itself (`exporters/export_recipes.py`) takes its profession, tier and
category labels from `enums/enum-names.json` (`CraftTier`,
`CraftingUICategory`) and `professions-client.json`; the Companion lore
directory is no longer read.
`export_recipes.py` lists a recipe's several outcomes
(`CraftRecipe_MultiOutputArray`) as `mo`, with the single normal/critical pair
as the first entry; the catalogue exposes it as `outputs`. 2,480 recipes carry
more than one outcome.

Cooldown and missing facilities were checked against all 7,930 class-1024
records. 2,262 recipes carry `CraftRecipe_CooldownDuration` (integers 35, 36
and 38), which is a duration-type key rather than seconds; the exporter
resolves the three keys through the client's `CooldownControl` record
(`CooldownControl_DurationMapList`: type 35 = 64,800 s, 36 = 237,600 s,
38 = 583,200 s) and stores `cooldown` (`cd`) in seconds on 2,262 recipes
(861 / 757 / 644). `CraftRecipe_Cooldown_MithrilResetCost` is present on 7,821
records (nonzero on 155, values 1–5) but is a store reset price, not a
cooldown duration, and stays out. `CraftRecipe_ExecutionTime` is the existing
`duration` (`ti`). Facility resolution is not the cause of the 357 recipes
without `facility`: every one of them omits `CraftRecipe_RequiredFacilityEffect`
in the client, so the absence is stated by the client.

| Catalogue field | Source | Stored / derived |
|---|---|---|
| `id` | `id` | stored |
| `result` | `r` (`[item id, quantity]`) | stored |
| `critical_result` | `cr` | stored |
| `outputs` | `mo` (`[[result, critical], …]`) | stored |
| `profession` | `p` | stored |
| `tier` | `t` | stored |
| `category` | `c` | stored |
| `critical_chance` | `ch` | stored |
| `duration` | `ti` (`CraftRecipe_ExecutionTime`) | stored |
| `cooldown` | `cd` (`CraftRecipe_CooldownDuration` key → `CooldownControl_DurationMapList`) | seconds, stored when resolved (2,262 recipes) |
| `ingredients` | `i` (`[item id, quantity]`) | stored |
| `optional_ingredients` | `o` (`[item id, quantity, chance]`) | stored |
| `xp` | `xp` (`CraftRecipe_XPReward`) | stored |
| `guild` | `gld` (`CraftRecipe_RequiredCraftGuild != 0`) | stored |
| `one_time` | `ot` (`CraftRecipe_OneTimeRecipe == 1`) | stored |
| `facility` | `fac` (`Effect_Name` of the class-718 record in `CraftRecipe_RequiredFacilityEffect`) | localized name, stored when resolved; 7,573 recipes have one, 357 state no such property |
| item `name` | `items[].n` | stored |
| item `quality` / `item_level` | `items[].q` / `.l` | stored |
| `professions` / `tiers` / `categories` | same keys | stored (labels per language) |

Migrated: `build_rezepte.py` (`web/rezepte-<lang>.js` identical in DE/EN/FR) and
`build_items.py` (`daten/items.json` identical).

Recipe edges (`recipe-edges.json`): `result` (normal and critical, `r`/`cr`) and
`ingredient` (required `i`, optional `o` with `optional: true`) — 41,488 edges.
The MCP recipe index reads the finished `web/rezepte-<lang>.js`.

## Item stats (`item-stats.json`)

`export_item_stats.py` reads the item records' `Mod_Array` and writes every
plain bonus with the curve behind it; `llb.catalogue.item_stats` passes the
fields through as the catalogue copy.

| Catalogue field | Source | Stored / derived |
|---|---|---|
| item id | only items of `items-meta.json` | filtered |
| `item_level` | root item level from `items-meta.json` | stored |
| `stats` | `Mod_Array` entry with operator 7, no level range, no description override; value = linear curve at the item level, rounded | derived |
| `curves` | the same entries with their progression id (`[key, progression id]`); armour appended last | derived |
| `labels` | `stats.json` names per language for every stat key | stored |

Armour comes from `Item_Armor_Value_Lookup_Table`. 92,224 items carry bonuses.
Two limits of the old lore export are kept on purpose so the site data does not
change: ranged bonuses (per-level curve ranges), overridden descriptions and
non-linear curves stay out, as the old `items.xml` parser dropped them too.
Against `items-stats-2026-11-08/items-stats.json` the result is field-identical
except 17 high-level items whose client records point at other stat curves than
the lore file (e.g. `70076EA3`: vitality 2851 today, 2500 in the lore file).

Migrated: `build_ratwerte.py` (advisor values, equality ignoring the build
timestamp; the 17 items show the client's newer values) and
`build_php_data.py`/`php_viewmodel.py` (`phpdata` identical in DE/EN/FR).

## Class stat contributions (`class-stats.json`)

`export_class_stats.py` reads each class record's
`AdvTable_DerivedStat_Configuration` and writes
`classes[key].contributions` as `[source key, target key, factor]`. Source and
target are the stat-type codes of the client's `DerivedStatType` enum, named
the way Companion names them (`MIGHT`, `PHYSICAL_MASTERY`, `EVADE`, …); codes
without a name and war-steed sources are dropped, as Companion drops them.
Companion's implicit pairs (armour → mitigation, tactical mastery → outgoing
healing) are its own knowledge and stay out.

The pairs behind a class's main stat equal `statContribs.xml` for all 12
classes; the advisor's derived main stat is identical
(`tests/test_class_stats.py`).

### Item edges (`item-edges.json`) and display groups (`item-variants-<language>.json`)

| kind | from | to | source |
|---|---|---|---|
| `requires_level` | item | level | `ml` |
| `requires_class` | item | class | `rc` |
| `member_of` | item | set | `set` (hex set id) |
| `same_as` | item | item | primary name, category, slot |

253,622 edges; one direction, ids only, vocabulary closed. A set id is written
hex, as the set table stores it; an item bound to several classes gives one
`requires_class` edge per class. `same_as` groups the
same object at different levels: the first non-empty name in DE, EN, FR order
plus category and slot, and every member points at the group's lowest id. The
rule groups by the primary name only, not by agreement across all three
languages; missing translations do not prevent grouping. This is the strict
ER relation: its category and slot constraints are intentional.

`item-variants-<language>.json` is separate display support for the website,
not an edge, equivalence relation, or ER fact. `llb.catalogue.items` groups
items with a name in that language by the website's normalized displayed name
alone, deliberately ignoring category and slot; the lowest id represents each
multi-item group. An item without a name in that language is omitted. This
allows the site's localized variant picker to match what it displays without
weakening `same_as`.

The rebuilt catalogue has 62,439 directed `same_as` edges in 13,312 groups
(75,751 members; largest group 218). `member_of` is the
set membership (`part_of` is reserved for instance → cluster). `sold_by` and
`bartered_for` sit in `vendor-edges.json` (194,900 edges; an item the item
catalogue does not hold gets no edge), `grants` in
`edges-<language>.json`; `dropped_in` is in `container-edges.json`.

The vocabulary and the entity directory live in `llb/catalogue/edges.py`; the
generated [`erd.md`](erd.md) is built from them with the counts of a real
build (`tools/build_erd.py`, drift test `tests/test_erd.py`).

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

## Vendor (`vendors.json`)

Sources: the vendor item export `vendor-items-2026-11-08/vendor-items.json`,
`did-positions-2026-11-03/positions.jsonl`, `npcs-2026-11-03/raw.jsonl`, the
client barter export (`barter-raw.json`; `barters.xml` as fallback), the neutral
`items.json` of this catalogue, and the place resolution `llb.catalogue.places`
(landblocks, geoAreas,
dungeons, the game's maps). Read by `llb.catalogue.vendors`.

| Catalogue field | Source | Stored / derived |
|---|---|---|
| `id` | `vendors` key of the vendor export, the NPC label key, the barterer id | stored (eight-digit hex, `%08X`) |
| `name` | `vendors[].n` (vendor); `lore/labels/<lang>/npc.xml` (pure barterer) | stored |
| `type` | `vendor` = has a vendor entry; `both` = also in the barter source; `barter` = only in the barter source and has a localized name | derived |
| `title` | `raw.jsonl` → NPC `OccupationTitle.texts`; barter export `OccupationTitle` for a barterer the NPC export does not list | stored (empty where the client names none) |
| `barters` | member of the barter source (`barters.xml`) | derived; absent for a plain vendor |
| `places[].region`, `.latitude`, `.longitude`, `.block` | `positions.jsonl` (coordinates rounded to 5 decimals, `instance == 0`) | stored (region is dropped for a resolved room, as the game has it) |
| `places[].map_id` | `game_maps.GameMaps.attribute` per position; `null` when the map list has no landscape (`tier` 1) and for a room | derived |
| `places[].place` | landblock (area/dungeon per block and cell) + `geoAreas.xml`/`dungeons.xml` labels | derived; absent when the name is a placeholder ("Unexplored Territory") |
| `places[].chain` | ancestors of the area in `geoAreas.xml`, map id and tier from `maps_path` | derived; empty for a room (the client names no ancestors) |
| `places[].room_picture`, `.pin` | dungeon `basemapId` → `maps/maps/maps.xml` frame, moved onto the recorded crop (`interiors_path`) | derived; only when the frame holds the position |
| `stock` | `vendor-items.json` → `items` inverted to vendor → item ids, limited to the item catalogue | derived |
| `barter.source` | `client` for the export, `barters.xml` for the fallback | derived |
| `barter.vendors` | client export NPC `Barter_ProfileArray` → profile ids, in file order (`barters.xml` `<barterer>` in the fallback) | stored |
| `barter.profiles[].name` | client `Barter_Profile_Name` (DE/EN/FR); `barters.xml` name + `lore/labels/<lang>/barterers.xml` in the fallback | stored |
| `barter.profiles[].offers` | client `Barter_ItemListArray` (prices first, the reward last; a curve price keeps `[item, null, table]`); `barters.xml` `<barterProfile>` → `<barterEntry>` in the fallback | stored (definition order) |
| `barter.names` | neutral `items.json` for every price item a profile asks for; `lore/labels/<lang>/items.xml` in the fallback | stored |
| `barter.vendor_texts` | client barter export `vendors[].name`/`.title` for every barterer | stored (labels a barter row whose vendor has no page) |
| `sources` | sha256 of every input file | derived |

Two inputs are map material that is **not** part of the neutral layer yet and
stay documented parameters, not catalogue fields:

- `--maps` (`lotro-log-book/daten/karten.json`): map list with id, name and tier,
  used for the place chain and to drop region overviews.
- `--interiors` (`lotro-log-book/daten/innenkarten.json`): recorded crop boxes of
  the exported room pictures.

The barter offers are built inside the package from the client export
(`llb.catalogue.barter`, `build_from_export`) or, as a fallback, from the
Companion's `barters.xml` (`--barters` overrides the default). No website
file is read. A barterer without offers keeps its membership; a pure barterer
needs goods, so it only exists with an offer file.

Places in the client's test areas (Eyes and Guard Tavern, "Test", "Mount Test
Area") are marked by the place resolution and dropped; the two QA NPCs
`7003E002`/`7003DFFE` disappear with their only place. Which stored item a site
can show (a page, an icon, a search row) is the consumer's decision: the
catalogue stores every item it names.

Migrated: `lotro-log-book/build_haendler.py` (`daten/haendler.json`
byte-identical) and `lotro-log-book/tools/build_tauschwaren.py` — the latter
reads vendors and barter from `vendors.json` and still uses the website's
`daten/items.json` for the item namespace (page visibility, cleaned names and
levels, quest/deed reward sources) and the neutral `items.json` for the raw name
fallback.

The website's `daten/tausch.json` is gone: `build_php_data.py` and
`php_viewmodel.py` read `tauschwaren.json` for the PHP page models. Against the
lore run, `tauschwaren.json` differs only in the 5,565 curve prices (a row keeps
`qty: null` and the page says "price rises with level") and five profiles the
client extended since November.

## Mounts (`mounts.json`)

`exporters/export_mounts.py` reads record `70048B29`, the mount directory. It
carries one property, `Mount_SkillList`, with the skill of every mount: 688
entries on the 08.12.2026 client. Every entry is a class-827 skill record with
`Skill_Name`, `Skill_Desc`, `Collection_Piece_SourceDesc` (where the mount comes
from), `Collection_Hide_Entry`, `Collection_Webstore_Item`,
`Collection_Piece_DisplayEntDID` (the model), `Collection_Piece_CustomCamera` and
`Skill_Icon`. The export keeps every property; `llb.catalogue.mounts` publishes
what a mount page reads.

- **One mount is a size pair, not a skill.** A mount that exists for both rider
  sizes has two records, linked by `Skill_MountRacialConversionAnalog` in both
  directions (669 of 669 on this client). The link, not the name, is the
  grouping: "Yule Festival Pony" occurs in two different pairs, and in 76 pairs
  the two sizes carry different names ("Brauner" / "Braunes Pony").
- **The 19 war-steed skills are left out.** They carry the `Skill_Warsteed…`
  conversion properties and have no collection fields; they are the legendary
  war-steed's light/medium/heavy forms and its summon, not collectible mounts.
- Result: 335 mounts (334 pairs, one single) from 669 collection entries; 293
  visible, 42 retired. A mount is hidden when every variant carries
  `Collection_Hide_Entry = 1`, and sold in the store when any variant has a
  `Collection_Webstore_Item` (79 mounts).
- **Sizes are read from the English name only.** Descriptions are unusable: the
  Redhorn goats say "no horse could go", and German calls both sizes "Pferd"
  ("Pferd der Nacht"). A pair that names one size names the other by
  complement; a pair that carries the same word twice ("Hobby-horse", "Steed of
  the Horse-lords") names the mount, not a size, and stays unlabelled.
- The displayed name is the tall-rider variant's, so "Brauner" shows instead of
  "Braunes Pony"; both names stay in `variants`. The client text is cleaned the
  usual way (French `[m]`, `\q` quotes, collapsed spaces).
- The data has no level, region, price, speed or morale as a field. The source
  is one free sentence per mount (140 different sentences on this client); the
  description sometimes names morale and speed in prose. Consumers group the
  sentences; the catalogue does not guess.
- Icons decode like item symbols (32×32 surface records), so a mount page can
  show the skill's own icon. The model id (`Collection_Piece_DisplayEntDID`)
  names a record the export does not read.

## Tasks (`tasks.json`)

`llb.catalogue.tasks` reads the client export's `quests.json` and keeps the
records with `Quest_Category = 112`: 551 of 15,691 quests on the 08.12.2026
client. A task is a quest record, so it stays in `quests.json`; this file is a
view, and nothing that counts, lists or maps quests changes.

- The game word is "Task" (English), "Auftrag" (German) and "Tâche" (French) —
  an ordinary quest is an "Aufgabe". A task is taken from a task board, hands in
  trophies and pays experience and reputation; it has no dialogue, no chain and
  no item reward, and usually no repeat limit.
- Fields: `name` and `description` (DE/EN/FR), `level`
  (`Quest_ChallengeLevel`), `hand_in` (item id, name and number from
  `QuestEvent_ItemDID`/`QuestEvent_Number`, the same item appearing twice in the
  objective block is one entry), `faction` (`Quest_PositiveFaction`: id, name
  and reputation tier), `max_times` (`-1` = unlimited) and the client's whole
  `objectives` block with the board's texts (progress, billboard, role success
  and failure).
- 549 tasks name exactly one hand-in item, two name none; the usual number is 10.
  539 name a faction, nearly all at tier 2. 548 have no repeat limit.

## Baubles (`baubles.json`)

`exporters/export_baubles.py` reads the bauble directory. Falcon's Red Book
cites `7006CBA0` for it; in this client that record is a mob ("Gorthorog
Berserker"), and the directory with `Bauble_SkillList` sits at `7006CB0A`
(class 5734). 98 entries on the 08.12.2026 client. `llb.catalogue.baubles`
publishes one entry per bauble.

- A bauble is the third family of the Collections panel next to mounts and the
  title sets: fireworks, candles, placeable decorations, garden plots, sounds.
  All are class-827 skills filed under skill category 166 ("Standard Baubles");
  the panel membership comes from the directory, not the category.
- The client knows two more category-166 skills that no directory lists
  ("Foe-shot Fireworks", "Blue Fireworks", one with a nonsense source line).
  They are placeholders and stay out.
- Unlike a mount, a bauble has one record: no size pair, no
  `Skill_MountRacialConversionAnalog`. Fields: `name`, `description`, `source`
  (DE/EN/FR), `hidden`, `store`, `icon`.
- The source line is left out where it only repeats the description ("Places a
  blue dwarf-candle."), as the panel does. The sandstorm's source starts with
  the description and then names the vendor and reputation tier; it stays.
- On this client every panel bauble is visible (the one hidden entry was one of
  the two placeholders) and six are sold in the store.

## Collections (`collections.json`)

`exporters/export_collections.py` reads record `700400A9` (class 3994), the
directory whose `CollectionControl_CollectionList` names every set in the game's
Collections panel, and the class-3996 records behind it. 29 sets on the
08.12.2026 client, 22 for mounts and 7 for pets, 131 pieces in total.
`llb.catalogue.collections` publishes one entry per set.

- A set bundles mounts or pets; collecting every piece earns its title. The
  pieces are mount or pet skill ids, the same ids the mount catalogue's
  variants carry, so a consumer joins them directly.
- `titles` renders the reward's client template (`Collection_TreasureDID` →
  class-1406 QuestTreasure → `QuestTreasure_FixedTitleArray` → title record)
  the same way the title catalogue does: "Spring in His / Her step",
  "Freund / Freundin düsterer Kumpanen". Two sets ("Festliche Rösser 2015")
  grant no title.
- The client files the two rider sizes as two sets with the same name — eleven
  pairs, once for hobbit/dwarf, once for man/elf/beorning/high-elf
  (`Usage_RequiredRaces` as the race keys `races`). The race codes are the
  races export's (81 hobbit, 73 dwarf, 23 man, 65 elf, 114 beorning, 117
  high-elf).
- The title records are not part of this export; the catalogue stage joins
  `titles-raw.json` for their names, like `tasks.json` joins items and
  factions.

## Deed and quest structure fields (`catalogue.json`)

`llb.catalogue.structure` adds the language-neutral fields documented in
[`catalogue-structure.md`](catalogue-structure.md) without changing `path`.
Deeds read `Accomplishment_Category` (type table from Companion
`DeedsLoader.handleDeedType`), `Accomplishment_UIFilter` (client enum 587202826),
`Accomplishment_UITab` (client enum 587202588), `Accomplishment_MinLevelToStart`
for `min_level` and record `70008CDB` from `raw.jsonl` for `deed_group`. Their
places come from objective events
(`Quest_MonsterDivision` enum 587202657, `Quest_MonsterRegion` /
`QuestEvent_TerritoryDID` area records, `QuestEvent_QuestCompleteCategory`
`QuestCategory` labels, `QuestEvent_QuestComplete` quest/deed references, and
`LandmarkDID`/`MonsterDID`/`ItemDID`/`NPCTalk` cell-0 blocks), `locations.json`
landblocks, and the existing path place as last fallback; placeholder area names
are dropped and ambiguous evidence stays a sorted multi-value array. Quests read
`Quest_Category`, `DefaultPermissionBlobStruct.Usage_RequiredClassList` mapped
through `classes.json`, WorldEvent condition/objective ids mapped through the
checked-in festival property-name table built from Companion `worldEvents.xml`,
and places from the existing path place, category aliases (including `Mûr Ghala:`
/ `Draugardh:` suffix zones and single-zone aliases), instance-finder clusters
and single-zone giver/location blocks; `theme:other` gaps stay empty. The
explicit tables are `llb/catalogue/structure_tables.json`. `raw.jsonl`,
`classes.json` and `instance-finder.json` hashes are recorded in the catalogue
`source_manifest`/`sources` block when present. On the 09.12.2026 client the
resolved rule leaves 49 Delvings and the documented regional/instance gaps
without a deed zone, and 598 of 761 `theme:other` quests without a zone.

## Epic story model (`catalogue.json`, schema 3)

`llb.catalogue.epic` reads only the client quest records: the English
`QuestCategory` label for chain/book/arc, the English title for chapter key and
side-content patterns, `Quest_NextQuest` and the `DefaultPermissionBlobStruct`
quest requirements for the link graph, `Quest_IsInstanceQuest` /
`Quest_ContainsInstanceQuest` and the instance title for instance parts, and
`Quest_MaxTimesCompletable` for repeatable side content. It emits per-quest
`epic`, top-level `epic_chains` and `epic_stations`; raw quest fields,
`previous_quests`/`pq` and progress are untouched. Consumer semantics, honest
branch rules and the Lua `ep` mapping are in
[`catalogue-epic.md`](catalogue-epic.md).
