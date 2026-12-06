# LOTRO data export

## What is this for?

The game's data files contain everything the client shows you: every quest, every
deed, every item, every recipe, every vendor, every place — in German, English
and French. This tool reads them and writes the content out as data. Not a
sample: the complete lists, together with the links between them.

- **Quests** — what you have to do, what the text says, and who hands it out.
- **Items** — what they do, where they come from, and which vendor sells them.
- **Recipes** — what they need, and where the recipe itself can be found.
- **Places** — areas and landmarks, each with its map position.
- **Coordinates** — where every quest target, NPC, creature and object stands, as
  longitude and latitude. The maps are drawn from exactly these numbers.

It only reads: nothing in the game changes, and the client can stay closed. The
files are meant for programs — the [LOTRO Log Book](https://llb.sirhexalot.de)
builds its pages and maps from them, and the Magic Quest Log plugin shows them in
game. LOTRO Companion is not needed.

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
line and how to check it: [docs/development.md](docs/development.md).

## Licence

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). The game content
the export reads belongs to its rights holders; the licence covers the code, not
the data.
