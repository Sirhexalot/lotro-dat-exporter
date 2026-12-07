# DAT map and terrain images

## Scope and answer

This note describes both the Java reference path used by `lotro-log-book` and
the Python map-image exporter in this repository. The map and terrain outputs
are **decoded raster images**, not height fields. Map and interior picture
export now works without Java; terrain export is outside this map-only path.

- map images are addressed directly by the `image` resource ID in
  `map-definitions.json`;
- radar terrain tiles are addressed indirectly by region/block coordinates.
  The exporter must resolve a DAT property record to an image resource ID first;
- terrain still needs request selection, missing-tile bookkeeping, tile naming,
  coordinate orientation, pyramids, coverage and previews.

The existing Python DAT archive reader can supply read-only resource bytes, and
the repository already has a property decoder and a height-map reader. None of
those facts implies that a height-map record is the source of the displayed
terrain raster.

## What the Java path reads and writes

### Map and interior pictures

`lotro-log-book/dat/MapExport.java` accepts
`CLIENT_DIR LOCALE OUT_DIR DID...`. It makes a `DataFacade` for the selected
locale, calls `DatIconsUtils.buildImageFile(facade, did, target)` for each DID,
and writes `<DID>.png`. `hole_karten.py` supplies the `image` value from the
neutral `map-definitions.json` records (after selecting catalogue maps and
including their parent chain). `tools/hole_innenkarten.py` uses the same
exporter for the client basemaps associated with used rooms and explicit door
destinations, then crops their blank margins consistently across languages.

The ID in `map-definitions.json` has two distinct meanings:

- `id` is the map's identity/navigation ID and is the output filename used by
  the website;
- `image` is the client DAT resource ID passed to `MapExport`.

Several map IDs can share one image ID; the Python caller copies the exported
resource under each map ID rather than moving it. The map definitions are read
from the UI layout resource `0x22000041` (`UI_Map_AreaData`, with each entry's
`UI_Map_ActiveElement`, `UI_Map_MapImage`, scale, offsets and region). Main map
images are JPEG data inside image resources; the Python map-definition
exporter locates the JPEG SOI marker and reads its dimensions. Java decodes the
image and emits PNG, not JPEG.

The Java `ImageLoader` reads a six-word surface header (two words skipped,
then width, height, format and pitch) before the payload. Its supported format
codes are RGB (`D3DFMT_R8G8B8`, 20), ARGB (`D3DFMT_A8R8G8B8`, 21), alpha-only
(`D3DFMT_A8`, 28), and JPEG (500); it does not dispatch DDS. It decodes these
to a `BufferedImage`, which `DatIconsUtils` writes as PNG. The common path for
parchment maps is JPEG, but the replacement should cover the other surface
formats as well unless a corpus-wide scan proves they do not occur in the
requested sets.

The map set used by the current website resolves to 226 landscape map records
and 213 distinct image IDs, per language (de/en/fr). Neutral definitions
contain 232 landscape records, 218 distinct image IDs. The 226/213 figure is
for the website catalogue map set including parents, not every record in the
client. Current interior selection finds 1,078 room-map records and 1,076
distinct image IDs, also per language. The neutral definitions contain 1,324
interior records (1,311 distinct image IDs). Definition counts and selected
export counts are different: the latter depends on the website's currently
used places and map entrances.

Main map dimensions are almost uniform: 231/232 definitions are 1024×768 and
one is 1024×766. Interior pictures are more varied; in the full definitions,
969 are 800×600, 311 are 1600×1200 and the rest include larger, portrait and
other aspect ratios. The interior exporter crops the drawn floor plan to a
4:3-padded box and records that crop because the crop changes the coordinate
frame.

### Radar terrain

`lotro-log-book/tools/ExportTerrain.java` accepts `CLIENT OUTPUT REQUESTS_TSV`.
Each TSV row is `(region, blockX, blockY)`. `DatRadarImageProvider` derives the
resource ID
`0x80100000 + region*0x10000 + blockX*0x100 + blockY`, loads that record's
properties, follows `UI_Map_GameMap` and reads `UI_Map_MapImage` from the nested
map properties. It then uses the same `DatIconsUtils.loadImage` decoder as the
map path and writes a PNG. A missing nested record or image is recorded as
unavailable; it is not an error to be patched with invented pixels.

These are already-rendered radar/terrain image tiles, **not raw height samples
or DDS files**. They use the same surface-image decoder (RGB/ARGB/A8/JPEG
formats); the exporter checks that decoded tile images are 200×200.
`tools/build_gelaende.py` selects candidate blocks from map frames and
additional overview frames, converts available PNGs to WebP, assembles up to
eight 2× downsampled pyramid levels, creates map thumbnails and 1280×960
previews, and writes manifests/coverage metadata. It preserves empty gaps and
uses the game-coordinate block grid (0.8 map units per block, origin
(-146.8, -124.4)); y is flipped when tiles are laid out. Those steps are
separate from image decoding and remain necessary in a Python port.

The DAT resource record for a height map is a different record family:
`0x80000000 + region*0x10000 + blockX*0x100 + blockY`, in `client_cell_<region>.dat`.
The existing `llb/dat/heightmap.py` documents its ID, version/marker header and
33×33 row-major unsigned-16-bit samples (height units are 1/32768; sample
spacing is 5 world units). Those records support height/position queries; they
are not what `ExportTerrain` writes to the website.

## Current volume and observed sizes

Counts below are from the checked-out website's map definitions, current
selection helpers, and the completed local terrain export cache on this
machine. The cache's client snapshot is version-specific.

| Output set | Per language / total | Observed dimensions and size |
|---|---:|---|
| Website landscape map images | 213 distinct images per language; 226 map IDs | 1024×768 in 231/232 definitions, one 1024×766 |
| Selected interior maps | 1,076 distinct images per language; 1,078 map IDs | Definitions most often 800×600 or 1600×1200; crop is applied after export |
| Radar terrain requests | 96,351 requested coordinates | 52,974 available; 43,377 unavailable |
| Available raw terrain PNGs in local cache | 52,974 files; 3.316 GB total | 200×200; median 68,716 bytes, p10 23,357, p90 92,058, min 195, max 114,729 bytes |

The direct Java map benchmark exported the full definition set (218 unique
images) as PNGs: about 425.3 MB (de), 428.4 MB (en) and 425.4 MB (fr);
median file size was about 1.98 MB. These are source PNGs before any website
conversion or interior crop.

The three languages are separate map/interior export runs, even where an
image's pixels happen to be identical. Terrain uses the German-locale
`DataFacade` in the present Java implementation and has no per-language
multiplier.

### Java runtime measured on this machine

The existing Java `MapExport` was compiled against the installed Companion
libraries, then run against the local client DATs. Exporting all 218 distinct
landscape image resources took 19.75 s (de), 20.09 s (en) and 19.92 s (fr);
each run reported 218 successful images and no missing results. This includes
Java process startup and DAT access, but not the website's per-map copy step.

For terrain, 96,351 requested coordinates took about 203 s of cumulative Java
wall time across an initial run and a manifest-based resume. The first run hit
the tool's 120 s limit after 60,000 coordinates; the resumed run took 82.68 s,
skipping those completed keys and processing the remaining 36,351. Together
they recorded 52,974 available images and 43,377 missing coordinates and wrote
3.316 GB of PNGs. A separate 1,000-coordinate known-present sample took 3.81 s
and wrote about 61.8 MB, consistent with the full run.

## Python map-image export

Run `exporters/export_map_images.py` from this repository:

```sh
python3 exporters/export_map_images.py --language de
python3 exporters/export_map_images.py --language en --limit 10 --output /path/to/out
```

The default definitions file is `../lotro-data/map-definitions.json`; override
it with `--definitions`. The output is `<output>/<language>/<image id>.png`,
with a default output root of `../lotro-data/map-images`. Existing PNGs are
skipped. `--limit` selects the first N distinct IDs in numeric order. The
exporter reads IDs from both `maps` and `interiors`.

All requested map and interior records examined are resource class 15
(`Surface`), not a different interior record type. Their six-word,
24-byte header has format 500 (`D3DFMT_JPEG`), zero header dimensions, and a
payload length followed by JPEG bytes. The Python path decodes that JPEG payload
with Pillow and writes RGB PNGs. The BGR/BGRA formats 20 and 21 used by some
icon records are **not** encountered in this map/interior set. Landscape and
interior images therefore use the same decoder; downstream cropping belongs
to the website workflow, not this raw exporter.

The definitions contain 218 distinct landscape image IDs and 1,311 distinct
interior image IDs; the union is 1,529 distinct IDs per language. Thus “218
images” is the landscape-only Java benchmark count, not the combined
maps-plus-interiors export count.

The PNG pixels are the decoded JPEG pixels in RGB. Java `ImageIO` and Pillow
can apply embedded ICC profiles with slightly different rounding: in a 30-map
comparison, 29 were byte-for-byte identical and one ICC-tagged image differed
by at most one channel value after profile conversion. The 10-image exact
acceptance sample excludes that ICC edge case.

On the current client snapshot, the combined export wrote 1,529 PNGs in each
language: 463,846,941 bytes (de, 58.68 s), 468,454,194 bytes (en, 58.77 s) and
463,803,682 bytes (fr, 59.42 s). The total is 1,396,104,817 bytes
(about 1.30 GiB) in 176.87 s cumulative wall time. These timings include Python
startup and DAT access; outputs were written to a temporary directory.

## Entrypoints and terrain outline

Website entrypoints:

- `hole_karten.py` → `MapExport.java`; takes `image` IDs from
  `map-definitions.json`, writes one output image per map ID.
- `tools/hole_innenkarten.py` → the same `hole_dat()` path; selects used
  interior maps, exports localized pictures, applies the shared crop and
  writes `daten/innenkarten.json`.
- `tools/build_gelaende.py` → `ExportTerrain.java`; prepares block requests,
  resumes from `tiles.jsonl`, then builds the WebP pyramid, previews and
  coverage data.
- `exporters/export_map_definitions.py` (this exporter repo) reads the main UI
  layout and client JPEG dimensions, and exports map/image associations and
  geographic frames. It does not currently export the terrain rasters.
- `exporters/export_map_images.py` exports landscape and interior images from
  their resource IDs without Java.

### Radar terrain without Java (`exporters/export_terrain.py`)

The radar path is ported. Per block `(region, x, y)`:

1. The block's properties live in `client_cell_<region>.dat` under the logical
   id `0x80400000 + region*0x10000 + x*256 + y`, decoded with the same
   `PropertyDecoder` as every other record.
2. `UI_Map_GameMap.UI_Map_MapImage` gives the image id.
3. That id is a surface record (format 500 JPEG) and is decoded by the same
   function the map images use.

Output and resume behaviour equal `ExportTerrain.java`: `r<region>/<y>_<x>.png`
and one compact JSON object per request in `tiles.jsonl`
(`key`, `region`, `x`, `y`, `available`, then `width`/`height` when present).
A block whose properties or image are absent is written as
`"available": false`; nothing is invented.

A 50-tile sample was pixel-identical to the Java output, the dedicated test
(`tests/test_terrain_tiles.py`) checks one tile and one absent block. The full
run over 96,351 requests writes the same 52,974 tiles and the same
`tiles.jsonl` values as the Java tool (0 differing rows by key); 52,949 of the
52,974 PNGs are pixel-identical. The 25 others sit in one cluster in region 6
(x 111–115, y 96–97) and decode with slightly different colours from the same
JPEG payload (Java's ImageIO against Pillow); the mean colour is identical, so
the difference is a decoder detail, not a different image. The
pyramid, coverage and preview build stay in the website
(`tools/build_gelaende.py`), which can read the same `raw/` directory.
