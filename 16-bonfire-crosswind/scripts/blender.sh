#!/bin/sh
set -eu
mkdir -p /tmp/crosswind_astra
rocm=$(dirname "$(readlink -f /opt/rocm/lib/libamdhip64.so)")
exec flatpak run --filesystem=/tmp/crosswind_astra --env=LD_LIBRARY_PATH="/app/lib:/app/lib/GL/default/lib:$rocm" org.blender.Blender -b --factory-startup --python-exit-code 1 "$@"
