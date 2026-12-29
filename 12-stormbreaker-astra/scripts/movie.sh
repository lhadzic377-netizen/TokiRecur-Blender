#!/bin/sh
set -eu
d=$(dirname "$(readlink -f "$0")")
root=$(dirname "$d")
sh "$d/bg.sh" "$root/Stormbreaker_Astra.blend" --python "$d/render.py" -- final
ffmpeg -v error -n -framerate 30 -start_number 1 -i "$root/frames/astra_%04d.jpg" \
    -frames:v 240 -vf "scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p" \
    -c:v libx264 -preset slow -crf 15 -colorspace bt709 -color_primaries bt709 \
    -color_trc bt709 -movflags +faststart "$root/Stormbreaker_Astra_1080p.mp4"
ffprobe -v error -count_frames -select_streams v:0 \
    -show_entries stream=width,height,r_frame_rate,codec_name,nb_read_frames,duration \
    -of default=nw=1 "$root/Stormbreaker_Astra_1080p.mp4"
