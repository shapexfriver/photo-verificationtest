# 상품 사진 AI 판별 모델 비교

팀 프로그램은 추가 학습한 분류 헤드를 사용하는 DDA를 기본 모델로 사용합니다. 이 실험은 수업 시연 후보인 Detectra OpenFake를 CPU에서 실행하고 DDA와 같은 입력으로 비교합니다. 시연과 평가는 터미널에서 동작합니다.

## 공개 상품 사진 100장 결과

| 지표 | 팀 DDA | Detectra OpenFake |
| --- | ---: | ---: |
| AI 생성 판정 기준 | 0.50 초과 | 0.95 이상 |
| 전체 정답 | 91/100 | 92/100 |
| AI 사진 탐지 | 48/50 | 42/50 |
| 실제 사진 오탐 | 7/50 | 0/50 |
| ROC AUC | 0.9716 | 0.9816 |
| 사진당 CPU 추론 시간 중앙값 | 7.64초 | 1.39초 |

Detectra는 이 표본에서 실제 사진 오탐을 7건 줄였고 AI 사진을 6장 덜 탐지했습니다. 전체 정답 차이는 1장입니다. Detectra는 빠른 시연과 오탐을 줄이는 데 유리했고, DDA는 AI 사진을 더 많이 찾았습니다. 서비스의 기본 모델을 바꾸려면 실제 거래 환경과 가까운 별도 평가에서 두 모델의 오탐과 미탐을 다시 비교할 필요가 있습니다.

추론 시간은 같은 PC에서 수집한 값이며 업로드, 출처 검사, 히트맵 생성 시간은 제외했습니다. AI 표본에는 데이터셋에 표기된 생성기 16종이 포함됩니다.

[사진별 점수와 예측 CSV](arena_product_100_results.csv) · [집계 및 생성기별 결과 JSON](arena_product_100_summary.json)

## Detectra로 사진 한 장 시연

저장소 루트에서 PowerShell을 열고 Python 3.12 환경으로 아래 명령을 실행합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install Pillow==12.3.0 onnxruntime==1.32.0
New-Item -ItemType Directory -Force .\weights
curl.exe --fail --location "https://huggingface.co/s-gehring/detectra-openfake/resolve/c84565e5bf8969d95908e12844f551e77ae87105/model.onnx" --output .\weights\model.onnx
.\.venv\Scripts\python.exe .\tools\model-benchmark\run_detector.py detectra .\weights --image "C:\경로\상품사진.jpg" --threads 3
```

`score`는 모델의 AI 생성 신호를 0에서 1 사이로 보정한 값입니다. `flagged_ai`는 Detectra 제작자 기준인 0.95부터 참입니다. DDA는 기존 프로젝트에서 사용하는 0.50 초과 조건으로 평가합니다. 점수만으로 거래 안전성이나 사진의 진위를 확정할 수 없습니다.

Detectra는 짧은 변 440픽셀로 맞춘 뒤 중앙 384×384를 분석합니다. 첫 보정 점수가 0.50 이상 0.95 미만이면 더 큰 크기의 중앙 영역도 분석하고 그중 가장 높은 점수를 사용합니다. 이 절차는 공개 모델의 활용 방법을 Python으로 구현한 것이며 이미지 리샘플링은 Pillow를 사용합니다.

카메라에서 저장한 MPO 사진을 터미널 시연에 넣으면 대표 프레임을 사용합니다. 팀 웹 화면에서 MPO를 받는 기능은 별도 변경이 필요합니다.

## 공개 상품 사진으로 비교 재현

[AI Detector Arena Benchmark v0.1](https://github.com/AI-Detect-Arena/benchmark-dataset/blob/main/dataset_card.md)의 [공식 ZIP](https://aidetectarena-benchmark.nyc3.cdn.digitaloceanspaces.com/datasets-archive/benchmark-v0.1.zip)을 받습니다. Product 분류에서 점수를 보기 전에 실제 50장과 생성 50장을 고정했습니다. 생성 사진은 생성기별로 번갈아 뽑았습니다. 실제 사진은 Unsplash 상품 사진입니다.

각 사진의 방향을 보정하고 긴 변이 최대 1,600픽셀이 되도록 줄인 뒤 JPEG 품질 95로 저장했습니다. 두 모델에 바이트까지 같은 파일을 전달합니다. 도구가 입력 파일의 SHA-256을 확인합니다.

첫 두 단계는 위 Detectra 환경으로 실행합니다. DDA는 팀 프로젝트의 설치와 가중치 준비가 끝난 폴더에서 가져옵니다. 평가 도구는 가중치를 읽으며 미세조정하거나 설치하지 않습니다.

```powershell
$teamProject = 'C:\경로\팀프로젝트'
$ddaPython = Join-Path $teamProject '.venv\Scripts\python.exe'
$bench = '.\tools\model-benchmark'
$python = '.\.venv\Scripts\python.exe'
& $python "$bench\prepare_sample.py" .\benchmark-v0.1.zip .\product-sample
& $python "$bench\run_detector.py" detectra .\weights .\product-sample --threads 3
& $ddaPython -B "$bench\run_detector.py" dda $teamProject .\product-sample --threads 3
& $python "$bench\summarize.py" .\product-sample .\results
```

실제 거래 글에는 어두운 휴대폰 촬영, 캡처, 메신저 압축 등 다른 조건이 섞입니다. 이 표본으로 서비스 전체 정확도를 추정하기 어렵고, 모델들의 학습 데이터와 겹치는 사진이 있는지도 검증하지 못했습니다. 평가 표본에서 임계값을 조정하지 않았습니다.

## 출처와 재사용

- **팀 원본 기여**는 기존 DDA 적용과 추가 학습한 분류 헤드입니다. 평가 도구는 [팀 프로그램](https://github.com/junha100/photo-verification)에 설치된 모델을 호출합니다.
- **이번 개인 작업**은 Detectra의 Windows 로컬 실행, 공개 평가 표본 추출, 두 모델의 점수와 오류 비교입니다. 모델 가중치와 원본 사진은 각 출처에서 받습니다.
- Detectra OpenFake의 가중치는 [모델 카드](https://huggingface.co/s-gehring/detectra-openfake#license)에 명시된 CC BY-NC 4.0 조건을 따릅니다. 서비스에 상업적으로 사용하려면 별도 허용 여부를 확인해야 합니다.
- 평가 사진의 개별 출처·이용 조건은 [데이터셋 카드](https://github.com/AI-Detect-Arena/benchmark-dataset/blob/main/dataset_card.md)에서 확인할 수 있습니다.
