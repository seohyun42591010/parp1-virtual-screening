---
name: parp1-virtual-screening-report
description: 저장된 PARP1 가상탐색 근거에서 Solar Pro4가 한국어 학술 원고를 독립 작성하고 DOCX와 실제 Word PDF를 검증하는 절차
---

# PARP1 연구 보고서 생성

OpenCode의 새 Solar Pro4 세션만 계획·한국어 원고·DOCX를 독립 작성하고 수정한다. 이 파일의 두 단계 위가 루트다. 기존 `report/` 전체(계획·원고·스크립트·검토 로그 포함), 구버전 생성기, 보관본과 과거 집필 지침을 열거나 재사용하지 않는다. 새 경량 작업본의 빈 `report/`에서 시작한다. 실험 재실행·설치·업로드 금지.

## 시작 및 근거

1. 루트에서 `python -X utf8 skill/scripts/verify_report_inputs.py` 실행. FAIL은 해결 전 중단한다. PARTIAL은 원본 미배포·연구 한계 등 사유별로 확인한다. 입력 검사는 문서 품질 판정과 분리한다.
2. `experiment/e3_3/`의 README.md, verified_corrections.md, report_blueprint.md, content_checklist.md, figure_table_manifest.json, asset_provenance.json과 `skill/references/e3_3_render_and_quality.md`를 읽는다. 작성 절차와 형식은 이 Skill과 연결된 현행 규칙만 적용한다.
3. 근거 순위는 **실제 원본·실행 코드·설정 > 최신 검증 정정(verified_corrections.md) > 이전 검산·정정 > 단계 요약**이다. `skill/references/evidence_map.md`로 CSV·JSON·설정을 찾아 `experiment/e1/`의 key_results.csv, candidate_summary.csv, model_inventory.csv와 대조한다. 원본 부재 시 source_checks.json과 검증된 경량 집계를 사용하고 대조 범위를 기록한다.
4. 평가 범위는 content_checklist.md에서 확인한다. `experiment/e3_1/reference_recheck.md`, `experiment/e2_1/verified_references.md` 및 정정표의 서지를 활용해 실제 본문 인용과 문헌을 연결한다. 미확인 DOI·학교 양식·저장소 URL·개인정보를 만들지 않는다.

## 계획 후 집필

- 먼저 절별 핵심 주장, 분모·근거, 주된 전달 수단과 쪽수 예산을 `report/plan.json`에 쓰고 조판 도구로 사전 검사한다. 절마다 청사진의 질문과 체크리스트를 연결한다. 통과 후 같은 계획으로 `report/manuscript.json`을 직접 작성한다.
- 표지·문헌 포함 12–14쪽 권장, **A4 본문 11pt, 최대 20쪽**. 표지 규정이 없으면 제목·초록을 첫 면에 둔다. 필수 내용·분석·가독성을 유지하며 압축한다.
- BRCA1/2와 PARP1 선정 → 데이터 정제·분할과 7종 모델 검증·채택 → 골격 다양성·위험 대응 전략 → 재도킹·병렬 처리·실패 편향 → 가중치 민감도와 기존 6종 → Mol2Mol 생성·원본 비교 범위와 5종의 상충관계 → 실측 검증 과제로 이어지는 학술 연구로 쓴다. 모든 필수 수치·선정 근거·한계는 체크리스트를 따른다. 예측·관측 실행값·실측을 구분한다.
- 한 주장에는 주된 표현 하나를 정한다. 표·그림은 인접 본문에서 번호로 인용하고 수치의 의미와 의사결정을 설명한다. **manifest 그림 6개와 표 7개를 각각 한 번만 사용**한다. 11종 구조와 ID를 유지한다. 긴 SMILES는 CSV에 둔다. 그림 장, 경로 부록, 과제 내부 호칭, AI 지시, 단계 코드 제목, 감사 문구, 불필요한 외국어와 일반론을 제거한다.

## 생성 및 승인

`skill/references/e3_3_render_and_quality.md`의 명령으로 새 원고를 `render_docx.py`로 조판하고 `verify_report_output.py`로 검사한다. 원고 의미·근거·중복·압축 검토와 실제 Word PDF 전 페이지 시각·확대 검사를 수행한다. 수정하면 재렌더링하고 전부 다시 확인한다. 과학·판독 오류는 FAIL이며 자동 검사만으로 또는 미검증 상태에서 전체 PASS를 부여하지 않는다.
