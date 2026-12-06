#!/bin/sh
# Start the export on macOS or Linux. The client folder is remembered in client.txt.
set -eu
cd "$(dirname "$0")"

CLIENT="${LOTRO_CLIENT:-}"
if [ -z "$CLIENT" ] && [ -f client.txt ]; then
    CLIENT="$(cat client.txt)"
fi
if [ -z "$CLIENT" ]; then
    for candidate in \
        "$HOME/Applications/Games/Der Herr der Ringe Online" \
        "/Applications/The Lord of the Rings Online" \
        "$HOME/Library/Application Support/Steam/steamapps/common/The Lord of the Rings Online"; do
        if [ -f "$candidate/client_gamelogic.dat" ]; then
            CLIENT="$candidate"
            break
        fi
    done
fi
if [ -z "$CLIENT" ]; then
    printf 'Folder with client_gamelogic.dat: '
    read -r CLIENT
fi
if [ ! -f "$CLIENT/client_gamelogic.dat" ]; then
    echo "There is no client_gamelogic.dat in: $CLIENT" >&2
    exit 1
fi
printf '%s\n' "$CLIENT" > client.txt

LANGS="${LOTRO_LANGUAGES:-de en fr}"
OUT="out/export-$(date +%Y-%m-%d)"
if [ -e "$OUT" ]; then
    OUT="$OUT-$(date +%H%M%S)"
fi

echo "LOTRO:     $CLIENT"
echo "Languages: $LANGS"
echo "Target:    $PWD/$OUT"
echo

# shellcheck disable=SC2086
python3 exporters/export_sources.py --client "$CLIENT" --discover --languages $LANGS --output "$OUT"

echo
echo "Done. The export is in $PWD/$OUT"
