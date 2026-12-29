#!/bin/sh
set -eu
scripts=$(dirname "$(readlink -f "$0")")
root=$(dirname "$scripts")
mkdir -p "$root/frames"
sh "$scripts/blender.sh" "$root/After_Rain.blend" --python "$scripts/render.py" -- final
ffmpeg -n -v error -framerate 30 -start_number 1 -i "$root/frames/rain_%04d.jpg" \
    -vf "scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p" \
    -frames:v 240 -c:v libx264 -preset slow -crf 14 -colorspace bt709 -color_primaries bt709 \
    -color_trc bt709 -movflags +faststart "$root/After_Rain_1080p.mp4"
ffprobe -v error -count_frames -show_entries stream=codec_name,width,height,r_frame_rate,duration,nb_read_frames:format=size -of compact "$root/After_Rain_1080p.mp4"
