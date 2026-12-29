#!/bin/sh
set -eu
root=$(dirname "$(readlink -f "$0")")
hip=$(dirname "$(readlink -f /opt/rocm/lib/libamdhip64.so)")
exec flatpak run --env=LD_LIBRARY_PATH="/app/lib:/app/lib/GL/default/lib:$hip" org.blender.Blender -b --factory-startup --python-exit-code 1 "$@"
