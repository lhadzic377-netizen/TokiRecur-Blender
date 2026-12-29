#!/bin/sh
# Renders 16-bit frames to /tmp, then encodes. Re-running resumes from finished frames.
set -eu
here=$(dirname "$(readlink -f "$0")"); root=$(dirname "$here"); frames=/tmp/first_light_frames
sh "$here/blender.sh" "$root/First_Light.blend" --python "$here/render.py" -- final "$frames"
ffmpeg -y -v error -framerate 30 -start_number 1 -i "$frames/first_light_%04d.png" -frames:v 240 \
  -vf "noise=alls=3:allf=t,scale=out_range=tv:out_color_matrix=bt709,format=yuv420p" \
  -c:v libx264 -preset slow -crf 14 -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -movflags +faststart "$root/First_Light_1080p.mp4"
ffprobe -v error -count_frames -show_entries stream=codec_name,width,height,r_frame_rate,duration,nb_read_frames:format=size -of compact "$root/First_Light_1080p.mp4"
