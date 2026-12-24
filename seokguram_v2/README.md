# 석굴암 v2

`build_seokguram.py` 하나로 건축 전체를 부재 단위로 만든다 (Blender 4.2+ / 5.x).
이전 `blender_seokguram/`과는 코드를 공유하지 않는다.

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b -P build_seokguram.py -- \
  --views front,inside,dome,back,above,outside --samples 256 --res 1920 1200 --out ./renders --save ./seokguram_v2.blend
```

- 평면·벽 치수: 윤재신(2020) 실측·설계 치수 / 구조: 국립중앙박물관 「세계문화유산 석굴암」 영상
- 추정값: 돔 높이, 덮개돌·광배 크기, 대좌 지름, 비도 천장 높이
- **미완성:** 본존불과 부조. `assets/buddha.glb`, `assets/relief_<이름>.png`(높이맵)를 넣으면 자동 배치된다.
