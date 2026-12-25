#!/bin/bash
# 석굴암 30초 영상 만들기 (g++, ffmpeg, python3 + numpy·scipy·pillow, 나눔 글꼴 필요)
#   bash make_video.sh [작업폴더] [폭=1920] [화소당 표본=6]
set -e
cd "$(dirname "$0")"; O=${1:-build}; X=${2:-1920}; N=${3:-6}; PY=${PYTHON:-python3}; mkdir -p "$O"; export GLIBC_TUNABLES=glibc.malloc.hugetlb=1
[ -x "$O/seokguram" ] && [ "$O/seokguram" -nt main.cpp ] && [ "$O/seokguram" -nt shots.h ] || g++ -O3 -march=native -ffast-math -std=c++17 -pthread main.cpp -o "$O/seokguram"
[ -f "$O/reliefs.bin" ] || $PY reliefs.py "$O"
[ -f "$O/model.bin" ] || "$O/seokguram" build "$O/reliefs.bin" "$O/model.bin"
# 장면별로 렌더링 (이미 끝난 장면은 건너뜀)
i=0; for r in "0 82" "82 214" "214 346" "346 466" "466 538" "538 634" "634 677" "677 720"; do set -- $r
  [ -f "$O/part_$i.mkv" ] || { "$O/seokguram" movie "$O/model.bin" $1 $2 $X $N | ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s ${X}x$((X*9/16)) -r 24 -i - -c:v libx264 -preset ultrafast -crf 8 -pix_fmt yuv444p "$O/tmp_$i.mkv" && mv "$O/tmp_$i.mkv" "$O/part_$i.mkv"; }; i=$((i+1)); done
bash mux.sh "$O" "$X"
