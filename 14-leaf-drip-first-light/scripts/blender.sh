#!/bin/sh
# Background Blender with the host ROCm runtime visible to this process only.
set -eu
hip=$(dirname "$(readlink -f /opt/rocm/lib/libamdhip64.so)")
mkdir -p /tmp/first_light_frames
exec flatpak run --filesystem=/tmp/first_light_frames --env=LD_LIBRARY_PATH="/app/lib:/app/lib/GL/default/lib:$hip" org.blender.Blender -b --factory-startup --python-exit-code 1 "$@"
