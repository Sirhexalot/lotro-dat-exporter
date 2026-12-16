# LOTRO data export

## What is this for?

The game knows a lot about itself: which quests exist, who hands them out, what
they give you, which vendor sells which item, which recipe needs what. All of
that is inside the client's data files, in German, English and French.

This tool takes that knowledge out and writes it down as one complete dataset.
Not a sample: every quest, every deed, every item, every recipe, every vendor,
every mount, every bauble, every collection, every task, every bird, every
encounter template, every place — and all the connections between them.
The built dataset is
published at
[Sirhexalot/lotro-data-catalogue](https://github.com/Sirhexalot/lotro-data-catalogue).

So it can answer questions like these:

- Who gives this quest, where does that person stand, and what do I get for
  finishing it?
- Which quests does this NPC hand out?
- Where does this item come from: a drop, a vendor, a barter, a quest reward?
- Which vendor sells it, and what does he want for it?
- Which ingredients does this recipe need, and where does the recipe itself come
  from?
- What does this deed ask for, and what does it reward?
- Where exactly is this quest target, this NPC, this creature, this object? Every
  position comes with map coordinates.

The point is the connections, not the lists: a quest without its giver is just a
text, an item without its source is just a name.

Nothing in the game is changed, and the client can stay closed. The result is a
folder of files that other programs read: the
[LOTRO Log Book](https://llb.sirhexalot.de) builds its pages, lists and maps from
it, and the Magic Quest Log plugin shows it in game. LOTRO Companion is not
needed.

You need **Python 3.9 or newer**, about **3 GB of free disk space** and **one to
three minutes**.

---

## Windows, step by step

### 1. Install Python

1. Open <https://www.python.org/downloads/>.
2. Click the big yellow **Download Python 3.x** button.
3. Run the file you downloaded.
4. **Important:** tick **“Add python.exe to PATH”** at the bottom of the first
   window. Without it, `start.bat` cannot find Python later.
5. Click **Install Now** and wait for “Setup was successful”.
6. Close the installer.

Nothing else needs to be configured.

### 2. Download the program

1. Click the green **Code** button at the top of this page, then **Download ZIP**.
2. Right-click the downloaded ZIP and choose **Extract All…**
3. Pick a folder, for example `C:\LOTRO-Export`.

That folder now contains `start.bat` and the `exporters` directory.

### 3. Start it

Double-click **`start.bat`**.

A black window opens. That is the Windows command prompt, and `start.bat` has
already put it in the right folder. You do not have to type anything except the
answers to two questions.

If Windows says **“Windows protected your PC”**: click **More info**, then
**Run anyway**. That warning appears because the file came from the internet.

### 4. The two questions

**The LOTRO folder.** The script looks for the client in the usual places:

| Installation | Folder |
|---|---|
| Standard (32 bit) | `C:\Program Files (x86)\StandingStoneGames\The Lord of the Rings Online` |
| Standard (64 bit) | `C:\Program Files\StandingStoneGames\The Lord of the Rings Online` |
| Steam | `C:\Program Files (x86)\Steam\steamapps\common\The Lord of the Rings Online` |

If it cannot find the folder, it asks for the path. `client_gamelogic.dat` must
be in that folder. The path is saved to `client.txt`, so the next run does not
ask again.

**The languages.** Press **Enter** for German, English and French. For one
language, type `de`, `en` or `fr`. Every language you pick must be installed in
the client, otherwise the export stops with a message.

The export then runs. When it finishes, the target folder opens in Explorer.

### 5. Where is the export?

In the `out` folder next to `start.bat`, named after today's date:

```
C:\LOTRO-Export\out\export-2026-12-06\
```

It contains:

| File | Content |
|---|---|
| `quests.json` | quests with objectives and texts |
| `deeds.json` | deeds |
| `areas.json` | areas |
| `landmarks.json` | landmarks |
| `locations.json` | positions of quest targets, with coordinates |
| `texts_de.json` (and so on) | all texts per language |
| `raw.jsonl` | the raw records, one per line |
| `manifest.json` | what ran, with counts and checksums |
| `inventory.tsv` | what the archive holds |

These files are meant for programs (the LOTRO Log Book and the Magic Quest Log
plugin), not for reading. A text editor can open them, but they are not pretty.

---

## When something goes wrong

**“Python was not found”**
Python is missing, or the PATH box was not ticked. Install Python again and tick
it. Then close the black window and start `start.bat` again.

**“In this folder there is no client_gamelogic.dat”**
The path is wrong. Open the LOTRO folder in Explorer and check that
`client_gamelogic.dat` is there. For Steam: right-click the game → Manage →
Browse local files.

**“Client language archives not installed: fr”**
The French language files are missing in the client. Either switch the language
once in the launcher so the files download, or export only `de en`.

**“No space left on device”**
Not enough disk space. The export needs about 3 GB, and twice that while it
runs.

**The client is downloading an update**
Wait until the patch has finished, then run the export again. It stops on
purpose if the game files change while it reads them.

**It seems stuck**
Nothing visible happens for about 20 seconds after the start. That is normal:
the client's tables are being read.

---

## Linux and macOS

`sh start.sh` does the same as `start.bat`. Details, paths and the manual
command: [docs/linux-macos.md](docs/linux-macos.md).

## For developers

How the decoder works, which files it writes, how to run it from the command
line and how to check it: [docs/development.md](docs/development.md). The
derived epic chains, chapter stations, variants and implication relations are
documented in [docs/catalogue-epic.md](docs/catalogue-epic.md). Read-only
research on non-Epic quest-category graphs is in
[docs/quest-arc-research.md](docs/quest-arc-research.md).

The neutral catalogue schema is documented in
[docs/catalogue.schema.md](docs/catalogue.schema.md), the file set and build
stages in [docs/catalogue-files.md](docs/catalogue-files.md) and the field
sources in [docs/sources.md](docs/sources.md). Since 2026-12-15 the catalogue
is schema 2: the visible area order keeps 8 regions and 78 zones, all 679
client area rows are accounted for in the new `areas.json` and the complete
`area_tree`, and the 21 removed legacy area keys are listed in
`area_aliases`.

## Licence

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). The game content
the export reads belongs to its rights holders; the licence covers the code, not
the data.
