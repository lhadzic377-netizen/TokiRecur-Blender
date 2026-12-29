#!/bin/sh
# Background Blender with the host ROCm runtime and the fire cache folder visible.
set -eu
hip=$(dirname "$(readlink -f /opt/rocm/lib/libamdhip64.so)")
mkdir -p /tmp/bonfire
exec flatpak run --filesystem=/tmp/bonfire --env=LD_LIBRARY_PATH="/app/lib:/app/lib/GL/default/lib:$hip" org.blender.Blender -b --factory-startup --python-exit-code 1 "$@"
