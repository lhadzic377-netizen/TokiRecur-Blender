#!/bin/bash
set -euo pipefail
root=/home/lukehadzic/starship-catch
trigger=()
if [[ ${1:-} == --after-preview ]]; then
    trigger=(--path-property="PathExists=$root/cache/approved-v2.ready")
fi
exec systemd-run --user --collect --unit=starship-catch-film "${trigger[@]}" \
    --working-directory="$root" --description="Ship 42 | Cycles 4K final and masters" \
    --property="StandardOutput=append:$root/cache/film.log" --property=StandardError=inherit \
    /usr/bin/systemd-inhibit --what=sleep --mode=block --why="Starship 4K film" \
    /usr/bin/bash "$root/scripts/run_film.sh"
