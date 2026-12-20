# PARP1 가상 선별 연구 — 보고서 독립 재생성 안내

## GitHub URL로 보고서 생성을 요청받은 AI 에이전트

1. 프로젝트 외부에서 시작하면 먼저 저장소 전체를 새 폴더에 clone하거나 ZIP으로 내려받아 압축을 푼다. `opencode.json`, `skill/`, `experiment/`가 있는 루트로 이동한다.
2. [AGENTS.md](AGENTS.md), [Skill](skill/SKILL.md), [Solar 실행 지침](experiment/e3_3/solar_rebuild_instructions.md)을 직접 읽는다. 아래 3–5절에 따라 환경을 확인하고 기존 제출 보고서를 제외한 별도 작업본을 만든다. `report/`가 비어 있는지 확인하고 모든 명령은 작업본 루트에서 실행한다.
3. 지정된 입력 검증, 계획·원고 작성, DOCX 조판, 출력 검증과 수동 검토를 순서대로 수행한다. 필수 자료나 실행 환경이 부족하면 대체 문서를 만들지 말고 제한 사항을 보고한다.

## 1. 목적과 범위

이 저장소는 E-3.8 보고서 작성에 사용한 E-3.7 버전의 Skill, 실험 결과, 설정, 그림·표 및 보고서 생성·검증 코드를 제공한다. 저장된 계산 근거를 사용하여 OpenCode의 Solar Pro4로 한국어 학술 연구 보고서를 독립적으로 재생성하는 것이 목적이다.

전체 ChEMBL 선별, 모델 재학습, 도킹 및 분자 생성의 재실행은 요구하지 않는다. 전체 원본 활동 데이터·좌표·D-2 생성 기록과 대형 모델 가중치가 포함되지 않아 전체 계산 실험의 재실행이나 원자료 전수 재검산을 보장하지 않는다. 생성형 모델의 특성상 독립 재생성 문서의 문장, 페이지 배치 및 파일 해시가 제출 문서와 같을 필요는 없다.

## 2. 저장소 구성

- `experiment/`: 저장된 실험 결과, 검증 근거, 그림 및 표 자료
- `skill/`: Skill 진입점(`SKILL.md`), 참조 지침, 보고서 조판·검증 코드
- `configs/`, `data/reference/`, `scripts/`: 실험 설정, 참조 정보 및 실험 코드
- `report/20250450_final_report.docx`: 제출 보고서 (재생성 입력이 아님)


## 3. 실행 환경

권장 환경은 Windows 11, Python 3.12, Microsoft Word 데스크톱(맑은 고딕 글꼴 사용 가능), OpenCode 및 사용 가능한 Upstage Solar Pro4 모델 연결이다. 인증 정보는 각 실행자의 환경에서 설정하며 저장소에 포함하지 않는다.

보고서 조판·검사에 필요한 Python 패키지는 `python-docx==1.2.0`, `Pillow`, `PyMuPDF`, `pywin32`이다. 기존에 설치되어 있으면 다시 설치하지 않는다. 필요한 경우 실행 환경 준비 단계에서 Python 3.12에 설치한다. 전체 실험용 모델이나 패키지 설치는 필요하지 않다.

## 4. 독립 재현용 작업 폴더 준비

GitHub에서 저장소를 다운로드하여 압축을 풀거나 clone한 뒤, `skill/`과 `experiment/`가 보이는 **저장소 루트**에서 PowerShell을 연다.

기존 Skill은 빈 `report/`에서 독립 집필을 시작하도록 설계되어 있다. 제출 보고서를 삭제하거나 옮기지 않고, `report/`와 Git 이력만 제외한 별도 작업 복사본을 만든다. 다음 명령은 다운로드한 원본 저장소를 변경하지 않는다. 대상 경로가 이미 존재하면 중단하므로 다른 새 폴더명을 사용한다.

```powershell
$ErrorActionPreference = 'Stop'
$src = (Get-Location).Path
if (-not (Test-Path -LiteralPath (Join-Path $src 'skill\SKILL.md') -PathType Leaf)) {
    throw '저장소 루트에서 실행하세요.'
}
$dst = Join-Path (Split-Path -Parent $src) ((Split-Path -Leaf $src) + '-reproduction')
if (Test-Path -LiteralPath $dst) {
    throw '재현 작업 폴더가 이미 존재합니다. 새 폴더명을 지정하세요.'
}
New-Item -ItemType Directory -Path $dst | Out-Null
Get-ChildItem -LiteralPath $src -Force |
    Where-Object { $_.Name -notin @('report', '.git') } |
    ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $dst -Recurse -Force }
New-Item -ItemType Directory -Path (Join-Path $dst 'report') | Out-Null
Set-Location -LiteralPath $dst
```

## 5. Python 환경 확인 및 입력 검증

이후 모든 명령은 위에서 만든 독립 재현 작업 폴더의 루트에서 실행한다. Windows Python Launcher가 설치되어 있다면 다음과 같이 Python 3.12의 실제 실행 경로를 확인한다. `py` 명령을 사용할 수 없는 환경에서는 `$py`에 설치된 Python 3.12의 `python.exe` 전체 경로를 지정한다.

```powershell
$py = (py -3.12 -c "import sys; print(sys.executable)")
if ($LASTEXITCODE -ne 0 -or -not $py -or -not (Test-Path -LiteralPath $py -PathType Leaf)) {
    throw 'Python 3.12 실행 경로를 확인하세요.'
}
$env:Path = (Split-Path -Parent $py) + ';' + $env:Path
$env:PYTHONDONTWRITEBYTECODE = '1'
& $py --version
& $py -c "import docx, PIL, pymupdf, win32com.client; print('Report dependencies OK')"
```

위 import 검사에서 패키지 누락이 확인된 경우에만 필요한 패키지를 설치한다.

```powershell
& $py -m pip install 'python-docx==1.2.0' Pillow PyMuPDF pywin32
```

입력 검증을 실행한다.

```powershell
& $py -B -X utf8 skill/scripts/verify_report_inputs.py
if ($LASTEXITCODE -ne 0) { throw '입력 검증 실패: 검사 결과를 확인하세요.' }
```

기존 경량 입력 검증은 PASS 12개, PARTIAL 3개, FAIL 0개였다. PARTIAL은 일부 원본 활동·좌표 자료 미포함, 전체 D-2 기록 미포함 및 ADMET 근거 경로 차이에 따른 제한이다. DOCX 조판 확인은 입력 검증 시 별도 `not_tested` 상태일 수 있다. 새 환경에서는 실제 출력 상태를 확인하고, FAIL이 발생하면 원인을 해결하기 전 집필하지 않는다.

## 6. OpenCode에서 Solar Pro4 독립 집필

`opencode.json` enables automatic Skill discovery; in OpenCode, enter `/skill` and select `parp1-virtual-screening-report`.

`skill/SKILL.md`와 전체 `skill/` 폴더는 저장소 내 원래 위치에 유지한다. 이 Skill은 저장소 루트 기준으로 실험 근거를 읽으므로 SKILL.md만 다른 위치에 복사하여 실행하지 않는다. 아래 프롬프트에서 경로를 직접 지정해 읽는 방식으로도 실행할 수 있으며, 별도 Skill 등록을 사용하는 경우에도 원본 프로젝트 경로 및 참조 관계를 유지한다.

독립 재현 폴더 루트에서 실행한다.

```powershell
opencode
```

새 세션에서 Solar Pro4(Upstage)를 선택한 후 다음 한 문장을 전달한다.

> 프로젝트 루트의 skill/SKILL.md와 experiment/e3_3/solar_rebuild_instructions.md를 읽고 모든 지침에 따라 한국어 학술 연구 보고서를 처음부터 독립적으로 작성해 줘.

Solar Pro4가 새 `report/plan.json`, `report/manuscript.json`을 작성하고 기존 범용 렌더러와 검증 코드를 사용해 DOCX 및 Word PDF를 생성한다. 실제 Word PDF 전 페이지의 판독성 및 과학적 내용은 별도로 검토하며 자동 검사만으로 전체 승인을 판단하지 않는다. 제출 보고서나 이전 원고를 작성 자료로 사용하지 않는다.

## 7. 재생성 결과 확인

새 작업 폴더의 `report/`에서 생성된 결과를 확인한다. 정상 완료 시 `final_report.docx`, `final_report_preview.pdf`, 계획·원고 JSON, 검증 결과 및 품질 검토 기록 등이 생성된다. 오류가 남으면 승인되지 않은 초안과 검증 결과를 구분하여 확인한다.

GitHub 다운로드 원본의 `report/20250450_final_report.docx`는 그대로 보존한다. 재생성 중간 산출물과 검증 기록은 별도 작업 폴더에 보관하며, 원본 저장소의 제출 보고서와 교체하거나 덮어쓰지 않는다.

## 8. 배포 및 한계

이 저장소는 경량 보고서 재생성용이다. 외부 모델 가중치, 원본 데이터 및 제3자 자료는 해당 출처와 배포 조건을 확인해야 한다. 공개 게시 전 포함 파일의 재배포 권한과 개인정보·비밀 키 노출 여부를 점검한다. 실험 출처와 라이선스 정보는 `experiment/e1/references_and_licenses.md` 및 모델별 근거 자료를 참고한다. 재생성 과정은 기존 실험을 새로 수행하거나 결과를 변경하는 작업이 아니다.
