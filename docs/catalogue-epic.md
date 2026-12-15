# Epic story chains, chapter stations and variants (catalogue schema 3)

The client files the epic story in `QuestCategory` labels (volumes, books,
Before the Shadow and the later story arcs) and links quests with
`Quest_NextQuest` and `DefaultPermissionBlobStruct` requirements. It has no
object for the chapter station the journal shows, even though a station often
holds several quests: class/race variants, solo and group versions, old and new
ids, mutually exclusive branches, sequential parts, or an instance part. The
catalogue derives that model once in `llb.catalogue.epic` and stores the
result in `catalogue.json`; website and plugin only read it.

The raw quest fields (`next_quest`, `previous_quests`, requirements, `pq`) are
not changed. In particular `pq` is built from `next_quest` and contains
alternative variants, so it is never used as a mandatory prerequisite list.

## Scope

Ten chains, in chain order:

| order | chain id | start |
|---|---|---|
| 1–5 | `epic:vol1` … `epic:vol5` (`Epic - Vol. I` … `V`) | false |
| 6 | `epic:before-the-shadow` (`Before the Shadow`) | **true** |
| 7 | `epic:black-book` (`The Black Book of Mordor`) | false |
| 8 | `epic:legacy-of-durin` (`The Legacy of Durin and the Trials of the Dwarves`) | false |
| 9 | `epic:song-of-waves-and-wind` (`The Song of Waves and Wind`) | false |
| 10 | `epic:verses-of-victory` (`...and the Verses of Victory`) | false |

`Epic Battles` categories and `Mission: Before the Shadow` are not part of the
story chains. The 09.12.2026 client export yields 1,554 epic quests (1,551
visible, 3 hidden developer placeholders), 61 book sections, 908 stations
and 37 stations in Before the Shadow.

## Per-quest field `epic`

Only quests in an epic category carry an `epic` object. It is identical in all
three languages and present on hidden records too; hidden entries retain their
`hidden_reason`.

| field | type | meaning |
|---|---|---|
| `chain` | string | Chain id from the table above. |
| `chain_order` | int | Chain order 1–10. |
| `start` | `true` (optional) | Present on every quest of a starting epic (`epic:before-the-shadow`). |
| `book` | string | `<chain>:<book>`; book key is `prologue`, `book-<n>`, `interlude`, `epilogue`, `afterword` or `book` for a story arc. |
| `book_order` | int | Reading order of the book inside the chain (0 prologue, 1… book, 50 interlude, 99 epilogue/afterword). |
| `book_kind` | string | `prologue`, `book`, `interlude`, `epilogue`, `afterword`, `arc` or `other`. |
| `role` | string | `chapter` (a story chapter, including an alternative choice), `instance` (an instance part joined to its chapter station) or `side`. |
| `side_kind` | string | Only on `role: "side"`: `optional`, `skip_intro`, `placeholder`, `prologue`, `intro`, `interlude`, `chronicle`, `expedition`, `repeatable`, `epilogue`, `afterword`, `instance` or `side`. |
| `station` | string | Station id `<chain>:<book>:<chapter>`; present on `chapter` and `instance` roles. |
| `chapter` | string | Chapter key inside the book: `1`, `2`, `4.1`, `foreword`, `prologue`, or `alt-<after>-<before>` for an unnumbered alternative choice. |
| `order` | int | 1-based position of the station in the chain (global across books of the chain). All quests of one station share it. |
| `counts_progress` | bool | `false` for stations in a prologue book and for all side content; `true` for chapter/instance stations of normal books and arcs. |
| `variants` | string[] (optional) | All *other* quest ids in the same station (sorted). Absent for a single-member station. |
| `implies` | string[] (optional) | Station ids transitively earlier in the same linear chain whose completion is implied by completing this station. Sorted by `order`; absent when empty. |

### Stations and variants

A station is one chapter unit: all quests with the same chapter key inside the
same book are one station, as are quests with the same title/alternative links
and instance parts whose title uniquely matches a chapter in the same book.
Consequences for consumers:

- any completed quest of a station (`station` plus its `variants`) fulfils the
  **station**; it does not claim that the other variants were played;
- `variants` is the explicit "same station as" set for a quest;
- an `instance` quest shares its chapter's `station`, `order`, `chapter`,
  `variants` and `implies`;
- side quests have no `station`, `order`, `variants` or `implies` and are never
  counted by the chain rules.

### Implications (`implies`)

`implies` is a list of station ids, not quest ids: completing any member of
the station implies that every listed earlier station is fulfilled. The list is
transitive: if station C implies B and B implies A, C also lists A.

The relation is derived from the client graph (completed/underway
prerequisites with operator 3 plus `Quest_NextQuest`; exclusions with operator
2 are never prerequisites), not from the chapter number alone:

- a normal linear chapter/arc implies all earlier stations in its chain;
- a parallel branch only implies what the client graph proves. In Vol. I Book 3
  Chapters 4, 5 and 6 are three parallel branches that all start after Chapter
  3 and converge at Chapter 7: Chapter 5 does **not** imply Chapter 4, Chapter
  6 does not imply 4 or 5, and Chapter 7 implies all three plus the common
  prefix;
- off-spine numbered chapters (Black Book 3.2 and 3.3 branch off 3.1 and are
  not required by 3.4 or later) are not silently implied by 3.4 onward;
- an unnumbered mutually exclusive choice between two numbered chapters (Vol.
  III Book 1 "Halros Should Go/Stay" between Chapters 4 and 5) is its own
  alternative station (`alt-4-5`), with both quests as `variants`; the next
  chapter implies that station;
- a fresh block/book start without a client link (for example Legacy of Durin
  5.1 or Song of Waves 10.1) inherits the preceding canonical chain, so the
  linear volume semantics stay intact;
- cross-chain links and side content never add a `implies` edge; side
  interludes that gate the next chapter (for example Black Book "Shades in the
  Swamp") still bridge the station before and after for the client graph, but
  remain side content and are not stations.

## Top-level metadata

`catalogue.json` adds two top-level arrays:

- `epic_chains`: one object per chain, sorted by `order`:
  `{id, order, start, books: [{id, order, kind, stations: [station_id…]}]}`.
  Books with no stations (old unnumbered prologues, interlude-only books,
  Afterwords) are kept with an empty `stations` list.
- `epic_stations`: one object per station, sorted by `(chain_order, order)`:
  `{id, chain, chain_order, book, book_order, book_kind, chapter, kind, order,
  members: [quest_id…], implies: [station_id…], counts_progress}`.
  `kind` is `chapter`, `foreword`, `prologue` or `alternative`. `members` is the
  sorted quest list of the station; `implies` is identical to the per-quest
  list.

## Lua

Quest records in `Quests_<lang>.lua` carry the same object under one nested
table `ep` with compact keys (empty lists omitted). `QuestDetails_<lang>.lua`
continues to hold only description, steps and targets and has no `ep`:

| Lua key | JSON field |
|---|---|
| `c` | `chain` |
| `co` | `chain_order` |
| `st` | `start` |
| `b` | `book` |
| `bo` | `book_order` |
| `bk` | `book_kind` |
| `r` | `role` |
| `sk` | `side_kind` |
| `s` | `station` |
| `ch` | `chapter` |
| `o` | `order` |
| `cp` | `counts_progress` |
| `v` | `variants` |
| `i` | `implies` |

Non-epic quests have no `ep`. The top-level `epic_chains` and `epic_stations`
arrays stay JSON-only; the plugin can group quests by their `ep` fields alone.

## Consumer recipe (no game-specific special cases)

1. Keep the raw character progress unchanged. For each completed quest id that
   has an `epic` object with `station`, mark its **station** fulfilled.
2. For every fulfilled station, add every station id in its `implies` list to
   the fulfilled stations. The list is already transitive.
3. A chapter station is shown as fulfilled if it is in that set; this is the
   "aus Kette erledigt" state. A station is not fulfilled just because its
   number is lower than a completed later station if a sibling branch or an
   off-spine chapter separates them.
4. `variants` lists the alternate ids of the same station; a raw completion of
   any one of them already fulfils the station in step 1.
5. Side content (`role: "side"`) is displayed separately and never counts as
   book/chain progress. `counts_progress: false` stations (prologues) are shown
   but not counted.

## Example: Before the Shadow

- `70061B9B` — Prologue, Chapter 1 — station
  `epic:before-the-shadow:prologue:1`, order 1, `start: true`,
  `counts_progress: false`.
- `70061BAB`, `7006254E`…`70062599`, `7006346D`, `70067346` — 13 variants of
  Prologue, Chapter 2 — one station `...:prologue:2`, order 2; each lists the
  other 12 in `variants`; implies station order 1.
- `70061BC9` — Book 1, Chapter 1 — station `...:book-1:1`, order 7; implies all
  six prologue stations; `counts_progress: true`.
- `70061BC7` (instance) shares station `...:prologue:5` with `70061BC6`.
- `7006685B` and `70066D5C` ("Skip Introduction") are side
  (`side_kind: "skip_intro"`), `70061B9A`/`70066BB2`/`70062B16`… are
  `intro`, and `70061CA8`/`70061CAA` are `afterword`; none has a station.
- The last chapter `70061CA3` (Book 3, Chapter 12) has order 37 and implies
  stations 1–36.

## Validation and tests

`llb.catalogue.epic._validate` enforces unique station membership, contiguous
order per chain, sorted/transitive `implies` strictly before the station,
matching `variants`, and empty station fields on side quests. The catalogue
repository's `validate_catalogue.py` additionally checks the top-level arrays
against every language's quest records. `tests/test_epic.py` covers linear
inference, variants, instance parts, skip-intro, repeatable/interlude/chronicle
side quests, the Halros choice, parallel branches, off-spine chapters, the
starting epic and the Feldobar export.
