#!/bin/sh
# 최신 관측과 ECMWF 앙상블을 받아 web/data.json을 새로 만든다. KMA_AUTHKEY가 필요하다.
set -e; cd "$(dirname "$0")"; mkdir -p cache
python3 obs.py cache/obs.pkl "$(TZ=Asia/Seoul date +%F)" > /dev/null
python3 -W ignore build.py cache/obs.pkl cache && mv cache/data.json web/data.json
find cache -name 'raw_*.npz' -mtime +3 -delete
