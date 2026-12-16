# Reviewed water areas

`exporters/export_water_areas.py` reads `client_cell_1.dat` and native 200×200
radar WebPs from region 1. Its neutral catalogue shard is `water-areas.json`
(`world` group when packed). This is a set of independently reviewed
observations, not a water inventory of region 1.

```sh
BASE=$(mktemp -d "$HOME/.cache/llb-water-areas.XXXXXX")
CLIENT="$HOME/Applications/Games/Der Herr der Ringe Online"
RADAR="$HOME/.cache/llb-terrain/public/070cf04009ac/r1/0"

uv run --no-project --with numpy --with scipy --with pillow \
  python exporters/export_water_areas.py --client "$CLIENT" --radar "$RADAR" \
  --output "$BASE/water-areas-raw.json"

python3 -m llb.catalogue.all --only water-areas \
  --water-areas-source "$BASE/water-areas-raw.json" --output "$BASE/catalogue"

uv run --no-project --with numpy --with scipy --with pillow \
  python tools/check_water_areas.py --client "$CLIENT" --radar "$RADAR" \
  --catalogue "$BASE/catalogue/water-areas.json"
```

The checker also accepts `water-areas.json.gz`. The catalogue stage has no
additional Python dependencies. A regular catalogue build picks up
`water-areas-raw.json` under `--data` if present; requesting this stage
explicitly without that input is an error.

## Fields

The shard uses the catalogue schema-1 envelope: `schema`, `kind`,
`generator_version`, `count` and a `water_areas` object keyed by stable
catalogue IDs. The IDs are editorial identifiers; the client has no known
single waterbody ID. `region` is the game region. `radar_version` identifies
the reviewed radar cache; `height_blocks` and `radar_blocks` count the
region's height records and the supplied native radar tiles respectively.

| Field | Meaning |
|---|---|
| `water_height` | Exact decoded float from the selected tag/height pair. Terrain samples use `raw × height_sample_scale` (`2000 / 65535`) in this coordinate system. |
| `source` | DAT archive, inclusive search bounds `[westX, southY, eastX, northY]`, tag-table byte offset, selected tag, all pairs in contributing `0x8051` records, matching `0x8001` IDs by block and number of equal samples per block. The evidence hash pins the matched terrain samples, encountered pairs and the relevant radar files. |
| `confidence`, `outline_status` | `supported` with `reviewed_extent` or `partial` permits rendering the supplied blocks. `candidate` with `unresolved` documents a testable height and explicitly has **no `blocks`**. |
| `seed`, `withheld_blocks` | `[blockX, blockY, pixelX, pixelY]` anchors the below-level component when supported. Withheld blocks are deliberately omitted even if connected. |
| `blocks` | North-up masks keyed by `blockY_blockX` at the shard's `resolution` (200). Each lists its two source IDs, `wet_pixels` and non-overlapping `[start, length]` runs in a flat row-major bitmap, walking west to east, then north to south. A run may cross a row. Outside the runs or in an absent block there is no renderable water from this shard. |
| `radar_checks` | Per-probe numerator counts `candidate`, `reference`, `intersection`, `union`, out of `pixels` native pixels. IoU is `intersection / union`. The candidate here is the unseeded below-level test so the measurement can be reproduced even when no geometry is released. Each row pins the radar file by SHA-256 and names the reference method. `other_heights`, when present, are sensitivity checks, not exported water levels. |

The source reader checks each used `0x8051` inset against all 1,089 samples
in the corresponding `0x8001` grid. It interpolates at native pixel centres
on the comparison grid's north-east to south-west triangle diagonal
(`height_interpolation`). It does not claim a decoded client water mesh.
A supported outline is the eight-connected component
below the observed level containing the seed in the reviewed rectangle, minus
withheld blocks. Reaching the rectangle boundary is an error. Changes to
the matched DAT samples, relevant radar files or reference counts require
review, not a blind extension to other blocks sharing the same tag.

- **Evendim:** Below `0x16 / 337.2549133300781`. The lake component was checked
  visually on the radar as a whole; the three numeric probes compare it to
  hand-traced reference outlines. Eight southern blocks around Annúminas are
  withheld because the water underneath the structures cannot establish a
  clean outline for a top-down overlay. The river east of the lake is not in
  this record.
- **Western Bree-land river:** Below `0x29 / 376.4706115722656`, with the
  previously reviewed seed. The two measured reference masks select dark
  brown radar pixels (`R ≤ 29, G ≤ 30, B ≤ 19, R ≥ B`), so brighter beds or
  reflections can differ from the height component; these percentages are
  not accuracy scores against exact shoreline geometry.
- **Shire pond:** `0x25 / 407.8431701660156` is a candidate. Its reference mask
  selects near-black radar pixels (`max(R,G,B) ≤ 22`), also found in shadows.
  The candidate IoU varies noticeably across the checked tiles; there is no
  exportable boundary at this point.

This shard adds neither depth values nor a collision surface. A consumer can
derive a visual depth from `water_height − terrain_height` within the mask.
The palette, resampling for the atlas and handling of visible structures and
terrain colour artifacts belong to the consumer.
