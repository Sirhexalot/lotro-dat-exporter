# Linux and macOS

Python 3.9 or newer is enough. macOS ships `python3`; on Linux install it with
your package manager (`sudo apt install python3`).

Then, in the project folder:

```sh
sh start.sh
```

`start.sh` looks for the client in the usual places, remembers the path in
`client.txt` and exports to `out/export-YYYY-MM-DD`. When that folder already
exists it adds a counter instead of overwriting it.

By hand, without the script:

```sh
python3 exporters/export_sources.py \
  --client "/Applications/The Lord of the Rings Online" \
  --discover \
  --languages de en fr
```

Without `--output` the export lands in `out/export-<date>`. Pass `--output` to
pick another folder; it must not exist yet.

Usual client folders:

| System | Folder |
|---|---|
| macOS | `~/Applications/Games/Der Herr der Ringe Online` |
| macOS | `/Applications/The Lord of the Rings Online` |
| Linux (Wine/Steam) | `~/.wine/drive_c/Program Files (x86)/StandingStoneGames/The Lord of the Rings Online` |

For everything else see the [README](../README.md) and
[development.md](development.md).
