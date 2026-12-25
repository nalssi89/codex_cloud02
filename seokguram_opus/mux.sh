#!/bin/bash
# 렌더링한 장면 + 자막 + 소리 → 완성 영상
set -e
cd "$(dirname "$0")"; O=${1:-build}; X=${2:-1920}; PY=${PYTHON:-python3}
$PY make_audio.py "$O/sound.wav"; $PY make_titles.py "$O" $X
for i in 0 1 2 3 4 5 6 7; do echo "file 'part_$i.mkv'"; done > "$O/list.txt"
# 자막: 그림 번호, 시작, 끝(초)
T=("0 0.9 3.25" "1 4.0 6.0" "2 6.3 8.5" "3 8.9 10.7" "4 11.0 12.4" "5 12.7 14.1" "6 15.0 18.4" "7 19.7 22.1" "8 23.0 26.0")
IN=(); F="[0:v]null[v0]"; k=0; for t in "${T[@]}"; do set -- $t; IN+=(-loop 1 -framerate 24 -t 30 -i "$O/title_$1.png"); j=$((k+1)); E=$(echo "$3-0.35" | bc); F="$F;[$j:v]format=rgba,fade=in:st=$2:d=0.45:alpha=1,fade=out:st=$E:d=0.35:alpha=1[t$j];[v$k][t$j]overlay=enable='between(t,$2,$3)'[v$j]"; k=$j; done
ffmpeg -v error -y -f concat -safe 0 -i "$O/list.txt" "${IN[@]}" -i "$O/sound.wav" -filter_complex "$F" -map "[v$k]" -map $((k+1)):a -t 30 -r 24 -c:v libx264 -preset slow -crf 20 -pix_fmt yuv420p -profile:v high -c:a aac -b:a 192k -movflags +faststart "$O/seokguram.mp4"
ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$O/seokguram.mp4"
