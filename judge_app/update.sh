#!/bin/sh
# 새 예보와 관측을 받아 채점하고 web/data.json을 새로 만든다. 매일 아침 7시 30분 이후에 한 번 돌리면 된다. 인증키는 필요 없다.
set -e; cd "$(dirname "$0")"; python3 build.py
