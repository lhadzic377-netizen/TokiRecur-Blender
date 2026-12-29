#!/bin/sh
# Background Blender with the host ROCm runtime and /tmp/below visible to this process only.
set -eu
hip=$(dirname "$(readlink -f /opt/rocm/lib/libamdhip64.so)")
mkdir -p /tmp/below
exec flatpak run --filesystem=/tmp/below --env=LD_LIBRARY_PATH="/app/lib:/app/lib/GL/default/lib:$hip" org.blender.Blender -b --factory-startup --python-exit-code 1 "$@"
