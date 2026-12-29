#!/bin/bash
set -euo pipefail
ROOT=/home/lukehadzic/starship-catch
prefix="$ROOT/renders/starship-catch-4k"
count=480
if [[ ${ENCODER_TEST:-0} == 1 ]]; then
    prefix="$ROOT/cache/encoder-test"
    count=1
fi
bash "$ROOT/scripts/blender.sh" convert_exr.py
for video in "$prefix-master.mov" "$prefix.mp4"; do
    ffprobe -v error -show_entries stream=codec_name,profile,width,height,r_frame_rate,nb_frames,duration,pix_fmt -of json "$video" |
        python3 -c 'import json,sys
stream, = json.load(sys.stdin)["streams"]
n = int(sys.argv[1])
print(stream)
assert (stream["width"],stream["height"],stream["r_frame_rate"]) == (3840,2160,"24/1")
assert int(stream["nb_frames"]) == n and abs(float(stream["duration"]) - n/24) < .001
expected = ("prores","HQ","yuv422p10le") if sys.argv[2].endswith(".mov") else ("h264","High","yuv420p")
assert (stream["codec_name"],stream["profile"],stream["pix_fmt"]) == expected' "$count" "$video"
    ffmpeg -v error -xerror -i "$video" -f null -
done
bash "$ROOT/scripts/disk_guard.sh"
