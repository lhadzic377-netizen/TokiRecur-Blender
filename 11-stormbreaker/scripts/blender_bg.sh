#!/bin/sh
# Background Blender with the host ROCm runtime visible to this process only.
# /opt/rocm/lib is a link through /etc, which the Flatpak sandbox replaces.
rocm=$(dirname "$(readlink -f /opt/rocm/lib/libamdhip64.so)")
exec flatpak run --env=LD_LIBRARY_PATH=/app/lib:/app/lib/GL/default/lib:"$rocm" org.blender.Blender -b "$@"
