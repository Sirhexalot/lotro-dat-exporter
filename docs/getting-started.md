# Getting started on Windows

This page is for people who have never run a Python script. Linux and macOS are
at the end.

What the program does: it reads the game files of your LOTRO client and writes
them out as JSON. It never changes anything in the game, and the client can stay
closed while it runs.

You need about **3 GB of free disk space** and **one to three minutes**.

---

## 1. Install Python

1. Open <https://www.python.org/downloads/>.
2. Click the big yellow **Download Python 3.x** button.
3. Run the file you downloaded.
4. **Important:** tick **“Add python.exe to PATH”** at the bottom of the first
   window. Without it, `start.bat` cannot find Python later.
5. Click **Install Now** and wait for “Setup was successful”.
6. Close the installer.

Nothing else needs to be configured.

## 2. Download the program

1. Open <https://github.com/Sirhexalot/lotro-dat-exporter>.
2. Click the green **Code** button, then **Download ZIP**.
3. Right-click the downloaded ZIP and choose **Extract All…**
4. Pick a folder, for example `C:\LOTRO-Export`.

That folder now contains `start.bat` and the `lotro_dat_exporter` directory.

## 3. Start it

Double-click **`start.bat`**.

A black window opens. That is the Windows command prompt, and `start.bat` has
already put it in the right folder. You do not have to type anything except the
answers to two questions.

If Windows says **“Windows protected your PC”**: click **More info**, then
**Run anyway**. That warning appears because the file came from the internet.

## 4. The two questions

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

## 5. Where is the export?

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
| `locations.json` | positions of quest targets |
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

Python 3.9 or newer is enough. macOS ships `python3`; on Linux install it with
your package manager (`sudo apt install python3`).

Then, in the project folder:

```sh
sh start.sh
```

`start.sh` looks for the client in the usual places, remembers the path in
`client.txt` and exports to `out/export-YYYY-MM-DD`.

By hand, without the script:

```sh
python3 exporters/export_sources.py \
  --client "/Applications/The Lord of the Rings Online" \
  --discover \
  --languages de en fr \
  --output export
```

Usual client folders:

| System | Folder |
|---|---|
| macOS | `~/Applications/Games/Der Herr der Ringe Online` |
| macOS | `/Applications/The Lord of the Rings Online` |
| Linux (Wine/Steam) | `~/.wine/drive_c/Program Files (x86)/StandingStoneGames/The Lord of the Rings Online` |

For the advanced parts (single exports, the catalogue, tests) see the
[README](../README.md).
