# Relics

The legendary relics are client class 2219 (`Runic*`): 706 records in the
09.12.2026 client. `exporters/export_relics.py` reads them into
`relics-raw.json`, `llb.catalogue.relics` turns them into `relics.json`.

## Not items

A relic is not an inventory item and is not in `items.json`:

| | count |
|---|---|
| only in `items.json` | 152 259 |
| only in class 2219 | 706 |
| in both (by id) | 0 |

No item record carries a class-2219 id, and none of the 706 names belongs to an
item (the two name matches are different items with different ids). The class
also lacks every item property: no `Item_Quality`, no `Item_Class`, no
`Inventory_*`, no `Usage_*` of an item. Its name property is `Runic_Name`.

The relation is the other way round. A relic is what a **sealed item** becomes:
`ItemAdvancement_RunicToCreate` on an item names the relic
(`containers-raw.json`, 391 items), and the loot classes 2229 (`relicsList`) and
2239 (`relicsTreasureGroup`) name relics. A relic can be deconstructed again;
`Runic_Deconstruction_TrophyListTemplate` names the trophy list that yields
heritage runes.

## What the client states

| property | filled | kept as |
|---|---|---|
| `Runic_Name` | 706 | `name` (DE/EN/FR), export markup cleaned |
| `Runic_Tier` | 706 | `tier` (the client's tier, 1..10, 51..100) |
| `Runic_Level` | 706 | `item_level` — the stat curves are evaluated here, not a character level |
| `Runic_Type` | 706 | `type` (raw bitmask) and `types` |
| `Relic_ValidContainerSlots` | 706 | `container_slots` (raw bitmask) and `slots` |
| `Mod_Array` | 706 | `stats` |
| `Runic_Deconstruction_Value` | 706 | `deconstruction_value` |
| `Runic_Deconstruction_TrophyListTemplate` | 706 | `refund` |
| `Runic_ExaminationIcon` | 706 | `icon` |
| `Runic_RequiredItemLevel` | 423 | `required_item_level` |
| `Usage_MinLevel` | 416 | `min_level` |
| `Relic_Group` | 69 | `group` |
| `Usage_RequiredClassList` | 69 | `required_classes` (through `classes.json`) |
| `Runic_Mod_Array` | 18 | `extra_stats` |
| `EffectGenerator_RunicEffectList` | 1 | `effects` (through `effects.json`) |

A stat mod names its stat id in `Mod_Modified`; `stats.json` resolves it to the
key (`VITALITY`, `CRITICAL_RATING`, …). A curve mod keeps the curve id and the
value at `item_level`; a constant keeps its value. Percentage stats are written
as percent and regen stats per minute, the same conversion `item-sets.json`
uses. A mod's `Mod_DescriptionOverride` rides on the mod as
`description_override`.

`Runic_Type` and `Relic_ValidContainerSlots` are bitmasks; the labels follow
LOTRO Companion's `MainDatRelicsLoader` (Apache 2.0, Damien Morcellet), which
decodes the same fields the same way:

| field | bits | labels |
|---|---|---|
| `Runic_Type` | 1 / 2 / 4 / 8 | `RUNE` / `SETTING` / `GEM` / `CRAFTED_RELIC` |
| `Relic_ValidContainerSlots` | 16 / 18 / 20 / 21 | `MAIN_HAND` / `RANGED_ITEM` / `CLASS_SLOT` / `BRIDLE` |

So `type` 7 = `["RUNE", "SETTING", "GEM"]` (the 9 old Insignia) and 15 = all
four (the 60 bridle Insignia); 1376256 = main hand, ranged item and class slot,
2097152 = bridle. Group 1 and 2 (the 69 insignia) are exactly the
class-restricted relics.

## Sources

* `sealed_items` — items whose `ItemAdvancement_RunicToCreate` is the relic
  (391 relics, from `containers-raw.json`)
* `relic_lists` — `relicsList` tables that list it with a drop frequency (109
  relics, 469 rows)
* `treasure_groups` — `relicsTreasureGroup` tables that name it with a weight
  (100 relics, 450 rows)
* `refund` — the trophy list and its heritage runes (`loot-tables.json` and
  `items.json`)

500 of 706 relics have one of those evidenced sources. 206 have none in the
09.12.2026 exports; the field stays absent, it is not guessed. The client
states no set membership, no stack size, no barter price and no vendor for a
relic, so `relics.json` has no such keys.

## Build

```sh
python3 exporters/export_relics.py \
  --client "$HOME/Applications/Games/Der Herr der Ringe Online" \
  --inventory ../lotro-data/full-dat-en-de-fr-2026-12-09/inventory.tsv \
  --output ../lotro-data/relics-raw.json

python3 -m llb.catalogue.all --output ~/.cache/llb-catalogue \
  --only effects,skills,titles,virtues,items,stats,item-sets,containers,relics
```

`relics-raw.json` sits at the data root like `missions-raw.json`;
`containers-raw.json`, `loot-tables.json`, `stats.json` and
`progressions.json` are read from the data root, `items.json`, `stats.json`,
`effects.json` and `classes.json` from the build output.
