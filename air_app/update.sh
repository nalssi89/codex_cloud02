#!/bin/sh
# 최신 예보로 web/data를 새로 만든다. 인증키는 필요 없다.
set -e; cd "$(dirname "$0")"; mkdir -p cache
python3 build.py cache
find cache -name '*.npz' -mtime +3 -delete
