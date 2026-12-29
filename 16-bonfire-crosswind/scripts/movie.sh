#!/bin/sh
set -eu
d=$(dirname "$(readlink -f "$0")")
root=$(dirname "$d")
if [ "${1:-}" != "--encode-only" ]; then
    if [ "${1:-}" != "--reuse-lighting" ]; then
        sh "$d/lighting_pass.sh"
    fi
    sh "$d/blender.sh" --python "$d/volume.py" -- all
    python3 "$d/finish.py" all
fi
# Keep the grain consistent at the loop boundary where inter-frame prediction resets.
ffmpeg -nostdin -v error -n -framerate 30 -start_number 1 -i /tmp/crosswind_astra/frames/cw_%04d.png \
    -frames:v 240 -an -vf 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p' \
    -c:v libx264 -g 1 -crf 14 -preset slow -movflags +faststart -color_trc bt709 \
    -colorspace bt709 -color_primaries bt709 "${2:-$root/Crosswind_1080p.mp4}"
