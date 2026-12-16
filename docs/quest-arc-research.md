# Quest-category arc research

This note records a read-only review of the 09.12.2026 English/German/French
client export. It describes graph evidence, not a new catalogue entity or an
official classification of story arcs.

## What the data establishes

The raw quest dump, `lotro-data/full-dat-en-de-fr-2026-12-09/quests.json`,
contains 15,702 records. `QuestCategory` is client enum 587202585, with 425
named categories and one quest without a category. The exporter documents the
category source and its structural fields in
[`catalogue-structure.md`](catalogue-structure.md); the catalogue schema keeps
`next_quest`, `previous_quests`, `requires_quests` and `requires_any`
([`catalogue.schema.md`](catalogue.schema.md), entry fields).

The repository distinguishes two relations: `follows` comes from
`Quest_NextQuest`, while `prerequisite` comes from quest/deed requirement fields
([`erd.md`](erd.md), edge kinds; [`sources.md`](sources.md), requirements).
Accordingly, `Quest_NextQuest` is evidence of a directed next/follows link only;
it does not establish prerequisite or unlock semantics.

### Reading requirement operators

The exporter stores prerequisite references, including their operator, and the
target ID space can contain either quests or deeds. A separate read-only review
of LOTRO Companion's parser found that `Usage_QuestRequirements` combines
conditions with AND, `Usage_QuestRequirements_OrList` with OR, and operator 3
(EQUAL) with status `0x30000000` means the referenced Achievable is completed.
These interpretations are external evidence, not independently documented by
the exporter repository. The review notes Companion source locations
`QuestRequirementsLoader.java:84–138, 248–294`,
`OperatorUtils.java:16–24`,
`QuestRequirementStateComputer.java:56–80, 85–138`, and
`QuestStatus.java:73–85`; no source commit or content hash was recorded, so
these line references are not a reproducible pinned citation.

## Candidate non-Epic subsets

The following are candidate subsets selected by category label, not generic
arcs. For this comparison, graph components are **undirected** connected
components over links internal to each subset: `NextQuest` links plus supported
AND prerequisite links. Counts below are from the read-only review of the
09.12.2026 dump; no component implies chronology or a required storyline.

| Category label | Category records | Quests in subset | Next links | AND prerequisite links | Components |
|---|---:|---:|---:|---:|---|
| Tales of the Kindred | 440 | 43 | 22 | 31 | one of 32 nodes; 11 isolated |
| The Lay of Rust and Rime | 293 | 21 | 0 | 15 | one of 16 nodes; 5 isolated |
| The Ballad of Bingo Boffin | 219 | 63 | 49 | 51 | one of 52 nodes; 11 isolated |

In *The Lay of Rust and Rime*, hidden Achievable reference `7004DAF9` resolves
to the deed/accomplishment “The Queen Regent’s Edict”, not a quest. This is a
useful reminder that an ID reference cannot be assumed to target a quest.

Category names do not establish a universal rule for discovering arcs. These
subsets are research candidates only; the graph can contain disconnected
quests, branches and deed references. Do not infer completion order, mandatory
story progression, or an official generic Arc entity from these counts.

## Existing Epic model is separate

The existing Epic model remains unchanged: 10 chains, 61 book sections, 908
stations and 1,554 Epic quests. Its schema and consumer semantics are already
documented in [`catalogue-epic.md`](catalogue-epic.md); this note does not
restate or propose changes to that model.

## Separate map-data observation

The same export review counted 232 maps, 1,324 interiors, 783 UI links and
2,744 door links in `map-definitions.json`; 23 maps have no DE/EN/FR name.
This is existing map-definition support for map UI, landmarks and vendors, as
documented in [`sources.md`](sources.md), “Map definitions”. It is separate
from quest-arc evidence and makes no proposal for a new map entity.

## Reproducibility boundary

Exporter documentation is the durable in-repository evidence for current field
semantics and output shape. The raw dump and the Companion source files cited
above were not pinned here by a repository revision or checksum. Therefore the
record-specific totals and Companion interpretation are a dated research
snapshot, not a reproducible claim from checked-in inputs. No exporter,
catalogue, website, plugin or test behavior is changed by this note.
