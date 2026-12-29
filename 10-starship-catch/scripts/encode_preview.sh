#!/usr/bin/env bash
set -euo pipefail
ROOT=/home/lukehadzic/starship-catch
COUNT=$(find "$ROOT/preview/frames" -maxdepth 1 -name 'frame_*.png' -size +1000c | wc -l)
if (( COUNT != 480 )); then
    echo "Expected 480 preview frames, found $COUNT" >&2
    exit 2
fi
ffmpeg -hide_banner -loglevel warning -y -framerate 24 -start_number 1 \
    -i "$ROOT/preview/frames/frame_%04d.png" -frames:v 480 \
    -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -movflags +faststart \
    "$ROOT/preview/starship-catch-preview.partial.mp4"
ffmpeg -nostdin -v error -xerror -i "$ROOT/preview/starship-catch-preview.partial.mp4" -f null -
mv "$ROOT/preview/starship-catch-preview.partial.mp4" "$ROOT/preview/starship-catch-preview.mp4"
ffprobe -v error -select_streams v:0 \
    -show_entries stream=codec_name,width,height,r_frame_rate,nb_frames,duration \
    -of json "$ROOT/preview/starship-catch-preview.mp4"
if [[ -f "$ROOT/cache/approved-v2.queued" ]]; then
    mv "$ROOT/cache/approved-v2.queued" "$ROOT/cache/approved-v2.ready"
fi
