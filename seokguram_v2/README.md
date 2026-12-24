# 석굴암 v2

기존 `blender_seokguram/`과 코드를 공유하지 않고 처음부터 다시 만든 모델 (Blender 4.2+ / 5.x).

| 전실에서 | 본존 |
|---|---|
| ![](preview/front.png) | ![](preview/buddha.png) |
| ![](preview/wall.png) | ![](preview/face.png) |
| ![](preview/above.png) | ![](preview/dome.png) |

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b -P build_seokguram.py -- \
  --views front,buddha,face,wall,dome,above,outside --samples 256 --res 1920 1200 \
  --out ./renders --save ./seokguram_v2.blend
```

## 만든 방법
- **건축:** 돌을 부재 단위로 만들었다. 평면·벽 치수는 윤재신(2020), 구조는 국립중앙박물관 영상.
- **본존:** 정면 사진에서 깊이를 추정해 앞면을 만들고, 옆모습 사진에 맞춰 앞뒤 두께를 정했다. 얼굴은 빛을 잘 받은 절반을 좌우로 대칭시켰다.
- **부조:** 패널별 실물 사진에서 깊이를 추정해 돋을새김으로 새겼다.
- 깊이 추정 모델: Depth Anything V2 Small (Apache 2.0). 처리 코드는 `tools/`(참고용, 원본 사진은 포함하지 않음).

## 실물과 다르거나 추정한 부분
- 본존의 등·옆면, 돔 높이, 덮개돌·광배 크기, 대좌 지름, 비도 천장 높이
- 사진을 구하지 못한 상은 다른 상을 좌우로 뒤집어 대신함: 지국천, 다문천, 팔부신중 3구
- 제자 8의 발 부분은 제자 7에서 가져옴 / 감실 좌상은 두 종류를 반복 / 제자·팔부신중의 배치 순서는 확인하지 못함

## 출처
- 부조 사진과 본존 옆모습: 한석홍 촬영, 국립문화유산연구원 소장, 공공누리 제1유형
- 본존 정면 사진: 국가유산청 국가유산포털
- 윤재신, 「석굴암의 돌은 말한다」, 『건축역사연구』 29(1), 2020
- 국립중앙박물관, 「세계문화유산 석굴암」 — https://youtu.be/HeHy3Ml3818
