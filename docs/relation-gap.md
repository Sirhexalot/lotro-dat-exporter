# Relation gap: LOTRO Companion's model against our edge vocabulary

Decision paper for freezing `schema: 1`. It lists the relations the LOTRO
Companion (LC) code models and this catalogue does not emit, and the relations
we emit that LC has no equivalent for. Nothing here is invented: every LC row
names the class and field that carries the relation, every "ours" row names the
file that carries it.

Sources:

- LC: `~/Developer/Lotro/companion/lotro-core/src/main/java/delta/games/lotro/`
  (`lore/quests/QuestDescription.java`, `lore/quests/Achievable.java`,
  `common/requirements/UsageRequirement.java`, `lore/instances/PrivateEncounter.java`,
  `lore/trade/barter/BarterEntry.java`, `lore/trade/vendor/VendorNpc.java`,
  `lore/travels/TravelRoute.java`, `lore/items/Item.java`,
  `lore/quests/objectives/LandmarkDetectionCondition.java`)
- Ours: `llb/catalogue/edges.py`, `docs/catalogue.schema.md`, a build in
  `~/.cache/llb-catalogue/` (`edges-*.json`, `item-edges.json`,
  `recipe-edges.json`, `vendor-edges.json`, `container-edges.json`,
  `instance-edges.json`).

Counts below are from the build of 2026-12-07.

## A. LC models it, we do not emit it

### Quests and deeds

| Relation | LC model (class / field) | Ours | Note |
|---|---|---|---|
| Quest → bestower NPC | `QuestDescription._bestowers` (`List<DialogElement>`, line 55) | `giver` is a name field; the giver exists as its own record | Candidate `bestowed_by` |
| Quest → next quest | `QuestDescription._nextQuest` (`Proxy<Achievable>`, line 57) | `next_quest` field on 3,427 entries | Candidate `follows` |
| Quest → previous quests | `AchievableProxiesResolver` (resolves back-references) | `previous_quests` field on 3,225 entries | The inverse of `follows`; no separate kind needed |
| Quest → maps | `Achievable._maps` (`List<MapDescription>`, line 81) | area path only (`located_in`) | Candidate `has_map` |
| Quest → quest loot | `Achievable._loots` (`AchievableLoots`, line 89) | container loot only (`dropped_in`) | Candidate `loots` |
| Quest → prerequisite quest | `Achievable._questRequirement` (`AbstractAchievableRequirement`, line 73) | `prerequisite` edges (7,979) | Covered |
| Quest → world event condition | `Achievable._worldEventsRequirement` (line 77) | not modelled | Niche |
| Quest → usage requirements | `Achievable._requirement` (`UsageRequirement`, line 43) | see the requirement table below | Partial |

### Usage requirements

`UsageRequirement.REQUIREMENT_CLASSES` lists twelve requirement kinds. We carry
`min_level` (quests, items), `reputation` (faction and tier, 8,651 entries) and
`requires_class` (items only) as fields or edges; the remaining kinds have no
representation. `requires_other` on 5,025 entries is a **boolean**: the entry
says "something else is required", not what.

| Relation | LC requirement class | Ours | Note |
|---|---|---|---|
| Quest → minimum level | `LevelRangeRequirement` | `min_level` field | Edge only on items |
| Quest → class | `ClassRequirement` | `requires_class` on items | Not on quests |
| Quest → race | `RaceRequirement` | — | Missing |
| Quest → faction | `FactionRequirement` | `reputation` field | No edge |
| Quest → profession | `ProfessionRequirement` | — | Missing |
| Quest → glory rank (PvMP) | `GloryRankRequirement` | — | Missing |
| Quest → effect | `EffectRequirement` | — | Missing |
| Quest → trait | `TraitRequirement` | — | Missing |
| Quest → difficulty | `DifficultyRequirement` | — | Missing |
| Quest → level cap | `LevelCapRequirement` | — | Missing |
| Quest → world event | `WorldEventRequirement` | — | Missing |
| Quest → completed quest | `QuestRequirement` | `prerequisite` | Covered |

### Instances, trade and travel

| Relation | LC model (class / field) | Ours | Note |
|---|---|---|---|
| Instance → quests | `PrivateEncounter._quests` (`PrivateEncounterQuests`, line 23) | not in the catalogue | Candidate `unlocks` |
| Instance → maps | `PrivateEncounter._mapDescriptions` (line 21) | not in the catalogue | |
| Barter → price items | `BarterEntry._toGive` (`List<ItemBarterEntryElement>`, line 14) | `bartered_for` is membership only | Prices stay in `vendors.json` |
| Vendor → sold items | `VendorNpc._sellLists` (`List<SellList>`, line 26) | `sold_by` (91,818) | Covered, as the inverse |
| Travel route → destination | `TravelRoute._destination` (line 21) | `travel.json`, no edges | |
| Travel route → requirements | `TravelRoute._requirements` (line 24) | `travel.json`, no edges | |
| Item → set | `Item.getSet()` (line 205) | `member_of` (11,159) | Covered |
| Quest/deed → landmark detection | `LandmarkDetectionCondition._landmark` (line 11) | `detects` (2,430) | LC keeps it inside the objective, not as a top-level relation |

## B. We emit it, LC has no equivalent

| Relation | Ours | LC | Note |
|---|---|---|---|
| `same_as` (item variant group) | 60,364 | none (`grep -r SameAs` finds nothing) | Ours alone |
| `requires_level` / `requires_class` as edges | 149,595 / 31,345 | attributes, not relations | Same information, different form |
| `detects` as its own relation | 2,430 | inside the objective | Form difference |
| `located_in` on the area tree | 33,196 | quest category and map list | Form difference |
| `part_of` instance → cluster | 166 | `InstanceTree` / `InstanceCategory` | Form difference |
| `dropped_in` item → container | 1,601,101 | `lore/items/Container` | LC models containers too, without an edge list |

The honest reading: LC holds most of the same information, but as object
graphs and attributes. What we have that it does not is the flattened,
typed, one-directional edge list with a stable id pair — and the item variant
group.

## C. Candidates for the vocabulary (not implemented)

| Candidate | From → to | Evidence | Size today |
|---|---|---|---|
| `bestowed_by` | quest, deed → npc | `QuestDescription._bestowers` | 9,319 quests with a giver |
| `follows` | quest → quest | `QuestDescription._nextQuest` | 3,427 fields |
| `unlocks` | instance → quest | `PrivateEncounter._quests` | not exported yet |
| `has_map` | quest, deed → map | `Achievable._maps` | not exported yet |
| `loots` | quest, deed → item | `Achievable._loots` | not exported yet |
| `requires` with a `kind` attribute | quest, deed → race/faction/profession/trait/effect/rank/difficulty/cap/event | the nine missing requirement classes | partial fields |
| price attributes on `bartered_for` | barter price items | `BarterEntry._toGive` | in `vendors.json` |

Recommendation for freezing `schema: 1`: take `bestowed_by` and `follows` now
(both are fully evidenced and change two fields into relations), add `unlocks`
and `has_map` with the next stage that exports the data, and keep the nine
requirement kinds as documented fields until a consumer needs them. A generic
`requires` edge would keep the vocabulary small but hide the kind; per-kind
edges would add nine kinds with a few hundred edges each.
