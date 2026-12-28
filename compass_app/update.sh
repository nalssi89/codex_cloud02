#!/bin/sh
# 관측과 이달의 계절예측을 받아 화면 자료를 새로 만든다. 매주 월요일 08시 전에 돌린다. KMA_AUTHKEY와 CDSAPI_KEY가 필요하다.
set -e
cd "$(dirname "$0")"
python3 fetch_obs.py
python3 fetch_seas.py || echo "계절예측을 받지 못해 지난 발표분을 씁니다"
python3 -W ignore build.py
