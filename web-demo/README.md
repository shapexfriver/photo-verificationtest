# 기존 웹 화면에서 Detectra 시연

[팀 프로젝트](https://github.com/junha100/photo-verification)의 설치가 끝난 Windows PC에서 실행합니다. 설치된 Python 환경, 기존 보조 모델 가중치, 웹 패키지를 빌려 씁니다. 앱 코드와 분석 기록은 이 폴더의 별도 로컬 폴더에 둡니다. 팀 프로젝트의 원본 소스는 읽기만 합니다.

## 첫 실행

[Detectra 가중치](../tools/model-benchmark/README.md#detectra로-사진-한-장-시연)를 받아 `weights/model.onnx`에 둡니다. 웹 서버가 사용하는 팀 Python에서도 ONNX Runtime을 불러올 수 있도록 패키지를 가중치 폴더에 설치합니다.

```powershell
$team = 'C:\경로\설치가-끝난-팀프로젝트'
$weights = Join-Path (Get-Location) 'weights'
& "$team\.venv\Scripts\python.exe" -m pip install --target "$weights\deps" onnxruntime==1.32.0
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\web-demo\start.ps1 -TeamProject $team -Weights $weights
```

[Detectra 웹 시연](http://127.0.0.1:5176)에서 **사진 확인 시작 → AI 생성 확인 → 사진 선택 → 빠른 버전 → 분석**을 누릅니다. 결과에 Detectra AI 점수와 95% 기준이 표시됩니다.

## 이번 변경의 범위

- 사진의 최종 판별에 Detectra OpenFake와 제작자의 95% 기준을 사용합니다. 기존 판별 모델은 비교용으로 표시합니다.
- 파일 출처, 주파수 분포, CLIP 보조 히트맵은 기존 웹앱 경로를 사용합니다. 웹앱 전체 응답에는 이 보조 처리 시간이 포함됩니다.
- 상품 사진 비교와 외부 설명을 사용하려면 로컬 시연 폴더 `web-demo/.local-app/.env`에 본인의 서비스 키를 설정하고 다시 실행해야 합니다.
- 시연은 팀 저장소의 `1bf40cbdc5a46d6fac9b34f31cf979e1dfab8592` 소스 구조를 기준으로 검증합니다. 다른 버전에서는 변경 파일 적용 여부를 실행할 때 확인합니다.

[공개 상품 사진 100장 평가와 모델 사용 조건](../tools/model-benchmark/README.md)
