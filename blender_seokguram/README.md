# 석굴암 Blender 절차적 모델

`seokguram.py` 하나로 석굴암 전체(전실 · 비도 · 주실 · 돔 · 본존불)를 생성합니다.
Blender 4.2 이상 / 5.x에서 동작합니다.

| 메인 (전실→본존) | 주실 내부 | 단면 조감 | 본존 얼굴 |
|---|---|---|---|
| ![](preview/seokguram_main.png) | ![](preview/seokguram_inside.png) | ![](preview/seokguram_cutaway.png) | ![](preview/seokguram_face.png) |

## 맥미니에서 실행

**GUI**: Blender → Scripting 탭 → `seokguram.py` 열기 → ▶ Run Script → F12

**터미널 (Metal GPU 자동 사용)**
```bash
/Applications/Blender.app/Contents/MacOS/Blender -b -P seokguram.py -- \
    --render --views main,inside,dome,face,cutaway \
    --samples 256 --res 1920 1080 --out ./renders --save ./seokguram.blend
```

| 옵션 | 설명 |
|---|---|
| `--render` | 렌더 실행 (없으면 장면만 생성) |
| `--views` | `main`, `inside`, `dome`(천장 올려다보기), `face`(본존 얼굴 클로즈업), `cutaway`(돔·지붕 숨김) |
| `--samples` | Cycles 샘플 수 |
| `--save` | `.blend` 파일 저장 |

## 구성 요소와 치수
- 주실 반지름 3.4 m, 돔 정점 ≈ 8.4 m, 본존은 중심에서 0.55 m 뒤
- 벽면 부조 15구(범천·제석천, 문수·보현, 십대제자, 뒷벽 중앙 십일면관음), 감실 10개
- 돔 5단 판석 + 주먹돌 3단×10개 + 연화 덮개돌, 뒷벽 연화 광배
- 본존: 항마촉지인, 팔각 연화대좌, 나발 ~960개
- 본존 얼굴: 320×192 고해상도 타원체에 `face_relief()` 변위 함수로 조각 (+ Subdivision)
  — 초승달 눈썹 능선, 반쯤 감은 눈과 눈꺼풀, 곧은 콧대·콧방울, 인중, 미소 띤 입술, 둥근 턱·통통한 뺨, 백호, 긴 귀
- 비도: 사천왕 4구, 팔각 돌기둥 2개 / 전실: 팔부신중 8구, 금강역사 2구

치수는 상징적 비례 기준(실측 아님)이며, 조각상은 기본 도형 조합이라 형태 묘사는 단순화되어 있습니다.
조절하려면 파일 상단 `R`, `WALL_H`, `BUDDHA_Y` 등의 상수를 바꾸세요.
