#!/bin/bash
set -euo pipefail
root=/home/lukehadzic/starship-catch
bash "$root/scripts/disk_guard.sh"
F=$(flatpak info --show-location org.blender.Blender)/files
cd "$F/blender"
export LD_LIBRARY_PATH="$F/lib:/opt/rocm/lib"
exec ./blender -b "${SCENE:-$root/starship-catch.blend}" --python-exit-code 1 --python "$root/scripts/$1"
