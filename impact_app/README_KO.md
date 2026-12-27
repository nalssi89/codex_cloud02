# 여파: 날씨 영향 예보

ECMWF 공개 앙상블 50개와 기상청 지상관측으로 62개 지점의 영향 12종 확률과 극한지수를 계산해 3D로 보여 준다.

- `update.sh`: 최신 자료로 `web/data.json`을 새로 만든다 (약 2~3분, 약 4GB 내려받음, `KMA_AUTHKEY` 필요)
- `web/`: 화면. 정적 파일이라 아무 웹서버에서나 열린다
- `hindcast.py` → `verify.py`: 과거 앙상블 114회분으로 검증하고 `calibration.npz`, `verification.json`을 만든다
- `tests/`: 지수 식, 값 재계산, 화면 점검
- `RUBRIC_KO.md`: 만들기 전에 정한 채점표. `SCORE_KO.md`: 측정 결과

9일 화면의 극한지수는 EFI와 같은 식을 쓰지만 기준이 이 지점의 관측(1996~2025년)이라 ECMWF의 EFI가 아니다.
주간 화면의 EFI는 ECMWF가 계산한 값이며 Open-Meteo에서 받는다(비상업 무료).
