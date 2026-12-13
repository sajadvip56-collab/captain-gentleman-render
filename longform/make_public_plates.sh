#!/bin/bash
# Ping-pong (seamless 714-frame loop starting at the X-ray hook frame 178) copies of each clip's DoF plate -> Remotion public/lf/
# Usage: make_public_plates.sh [--day N] CLIP...   (day 1 = work/plates, day N = work/plates_dayN). Overwrites public/lf (one episode at a time).
set -e
LF=/workspace/captain-gentleman-longform; PUB=/workspace/captain-gentleman-remotion/public/lf; mkdir -p $PUB
PL=$LF/work/plates
if [ "$1" = "--day" ]; then [ "$2" != "1" ] && PL=$LF/work/plates_day$2; shift 2; fi
for id in "$@"; do
  src=$PL/$id/dof_slow.mp4
  if [ -f "$PUB/$id.mp4" ] && [ "$PUB/$id.mp4" -nt "$src" ] && [ "$(cat $PUB/.$id.src 2>/dev/null)" = "$src" ]; then continue; fi
  ffmpeg -v error -y -i $src -filter_complex "[0:v]split=3[a][b][c];[a]trim=start_frame=178,setpts=PTS-STARTPTS[A];[b]reverse,trim=start_frame=1,setpts=PTS-STARTPTS[B];[c]trim=start_frame=1:end_frame=178,setpts=PTS-STARTPTS[C];[A][B][C]concat=n=3:v=1:a=0[o]" -map "[o]" -r 30 -c:v libx264 -crf 14 -preset fast -pix_fmt yuv420p -g 30 $PUB/$id.mp4
  echo "$src" > $PUB/.$id.src
  echo "$id $(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of csv=p=0 $PUB/$id.mp4)"
done
if [ -f $PL/ZI1/xray_hook.mp4 ] && [ "$(cat $PUB/.xray.src 2>/dev/null)" != "$PL" -o ! -f $PUB/xray_ZI1.mp4 ]; then
  ffmpeg -v error -y -i $PL/ZI1/xray_hook.mp4 -c:v libx264 -crf 14 -pix_fmt yuv420p -g 15 $PUB/xray_ZI1.mp4; echo "$PL" > $PUB/.xray.src; echo xray ok
fi
