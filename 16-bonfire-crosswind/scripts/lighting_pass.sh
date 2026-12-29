#!/bin/sh
set -eu
d=$(dirname "$(readlink -f "$0")")
project=$(dirname "$d")/Crosswind.blend
sh "$d/blender.sh" "$project" --python "$d/plates.py" -- depth
python3 "$d/depth.py"
sh "$d/blender.sh" "$project" --python "$d/plates.py" -- unlit all
