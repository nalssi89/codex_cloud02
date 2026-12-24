# 석굴암 v2

기존 `blender_seokguram/`과 코드를 공유하지 않고 처음부터 다시 만든 모델 (Blender 4.2+ / 5.x).

| 전실에서 | 본존 |
|---|---|
| ![](preview/front.png) | ![](preview/buddha.png) |
| ![](preview/wall.png) | ![](preview/face.png) |
| ![](preview/side.png) | ![](preview/above.png) |
| ![](preview/dome.png) | |

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b -P build_seokguram.py -- \
  --views front,buddha,face,wall,dome,above,outside --samples 256 --res 1920 1200 \
  --out ./renders --save ./seokguram_v2.blend
```

## 만든 방법
- **건축:** 돌을 부재 단위로 만들었다. 평면·벽 치수는 윤재신(2020), 구조는 국립중앙박물관 영상.
- **본존:** 서로 다른 각도의 사진 10장에서 카메라 위치와 깊이를 함께 풀어 입체로 복원했다(다시점 복원).
  1. Depth Anything 3 Base로 카메라 위치·깊이를 추정하고, LoFTR 특징점 1,631쌍으로 위치를 정밀 보정(오차 27 → 2.7 픽셀, 2016 px 기준)
  2. 고해상도 깊이(Depth Anything V2)를 부위별로 맞춰 융합 (사진 간 어긋남 중앙값 0.15%, 약 5 mm)
  3. 등은 옆모습 사진의 실제 윤곽으로 채우고, 머리카락(나발) 497개와 백호는 따로 심음
- **부조:** 패널별 실물 사진에서 깊이를 추정해 돋을새김으로 새겼다.
- 모델: Depth Anything V2 Small, Depth Anything 3 Base, LoFTR(모두 Apache 2.0). 처리 코드는 `tools/`(참고용, 원본 사진은 포함하지 않음).

## 실물과 다르거나 추정한 부분
- 본존의 등 한가운데 폭과 굴곡(사진 없음), 얼굴 요철의 깊이(온화한 인상에 맞춰 손으로 조정), 돔 높이, 덮개돌·광배 크기, 대좌 지름, 비도 천장 높이
- 사진을 구하지 못한 상은 다른 상을 좌우로 뒤집어 대신함: 지국천, 다문천, 팔부신중 3구
- 제자 8의 발 부분은 제자 7에서 가져옴 / 감실 좌상은 두 종류를 반복 / 제자·팔부신중의 배치 순서는 확인하지 못함

## 출처
- 부조 사진과 본존 옆모습: 한석홍 촬영, 국립문화유산연구원 소장, 공공누리 제1유형
- 본존 정면 사진: 국가유산청 국가유산포털 / 그 밖의 본존 참고 사진: 사용자 제공(형태 참고용, 저장소에 미포함)
- 윤재신, 「석굴암의 돌은 말한다」, 『건축역사연구』 29(1), 2020
- 국립중앙박물관, 「세계문화유산 석굴암」 — https://youtu.be/HeHy3Ml3818
