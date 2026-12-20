# E-3.3 원고 계약과 검증 절차

## 환경과 명령

루트 상대경로 기준. 입력 검증은 Python 표준 라이브러리, 조판은 Windows·맑은 고딕 일반/굵게·Python 3.12·python-docx 1.2·Pillow·PyMuPDF(pymupdf)·pywin32·데스크톱 Word 사용. 네트워크·실험 없이 제공된 PNG와 집계 표만 쓴다. Word 부재 시 PDF·판독성 미검증.

```powershell
python -X utf8 skill/scripts/verify_report_inputs.py
python -X utf8 skill/scripts/render_docx.py report/plan.json
python -X utf8 skill/scripts/render_docx.py report/manuscript.json report/draft_01.docx --pdf
python -X utf8 skill/scripts/verify_report_output.py report/manuscript.json report/draft_01.docx report/draft_01.pdf report/check_01.json
```

입력 FAIL 해결 후 report/를 준비한다. Solar가 2번 전 계획, 3번 전 계획에 따른 원고를 작성한다. 덮어쓰기 금지. 수정마다 draft_02.docx/.pdf, check_02.json과 check_02.pages처럼 회차를 함께 바꾼다. 전용 Word에서 읽기 전용으로 열어 PDF를 내보낸다. PDF 부재 시 최대 PARTIAL. 종료 코드·JSON 확인.

## JSON 스키마 (UTF-8)

- 계획은 {"plan":[...]} 형태로 8개 절 모두 작성한다. pages 소수 허용. claim에 핵심 주장, primary에 주 문단 주제 또는 자산 ID와 역할, evidence에 같은 순서로 실제 루트 상대경로, notes에 필드·분모를 쓴다. 예산·경로 사전 검사 후 집필한다.
- 원고는 동일 plan, 비지 않은 title·abstract(각 한 문단 문자열), blocks(배치 순 배열)로 구성한다. 아래는 문법 예시다.

```json
{
  "plan": [
    {"id":"models","pages":2,"claim":"<검증할 주장>","primary":"RMSE","evidence":["experiment/b1_1/validation.json"],"notes":"<필드와 분모>"}
  ],
  "title":"<연구 제목>",
  "abstract":"<한 문단 초록>",
  "blocks":[
    {"section":"models","type":"heading","text":"<연구 질문에 맞는 제목>"},
    {"section":"models","type":"p","text":"<그림 1의 비교와 판단>"},
    {"section":"models","type":"figure","id":"RMSE","caption":"<측정 대상·단위·분모>"},
    {"section":"screen","type":"table","id":"strategy","caption":"<비교군과 위험 기준>"}
  ]
}
```

- 절 ID는 `intro models screen dock lead expand discussion sources` 순. 같은 section의 블록은 연속 배치한다. heading, p, list, ref는 한 줄 text, sources는 문헌당 ref 하나로 본문 인용과 연결한다.
- figure/table은 manifest의 해당 section과 id, 번호 없는 caption만 제공한다. 등장 순서대로 그림 아래·표 위에 번호가 붙는다. 본문 p에서 `그림 1`, `표 1` 형식으로 인용한다. delta는 RF·ESOL·Affinity만, pose는 점선/실선과 투영 한계, seeds는 유효 내 고유율을 설명한다.
- 지정 프리셋만 쓴다. leads·generated 캡션은 Affinity(kcal/mol), CNNscore(0–1), CNNaffinity(pK)를 구별하고 generated에서는 CNNs·CNNa 약칭과 logS(log mol/L)를 설명한다. generated에는 출발 ID와 후보 절대값만 있다. 출발 수치는 leads·risk와 비교하고 변화는 delta 및 본문에서 해석한다. CSV 전용 열을 표 열로 소개하지 않는다.
- verified_corrections의 정밀도·부호 및 A, B, Δ, R, S와 최종 우선순위 식 표기를 따른다. P와 C 기준, PARPi 추론 대상, 재도킹 범위, 37/1,582=2.34%, 조정 시험 지표, D20024 +0.829와 주요 분모·ID를 본문이나 표에서 확인할 수 있게 한다. 그래프의 전수 수치 나열을 피한다.
- A4 좌우 25 mm, 상하 22 mm, 본문·목록·문헌 11pt, 표·캡션 10pt. 고정 열, 숫자·ID 줄바꿈 방지, 반복 머리글, 행 분할 금지, 그림과 캡션 연결, PAGE 필드 유지. 제목은 표적·방법 위주로 짧게 쓴다. ‘짧은 목록’, ‘도킹 친밀도’, ‘Affinity 전원 악화’, ‘parent 농도 범위 갈등’ 등 직역을 피한다. 내부 감사·수정 시각·지시 준수·서지 확인 작업 로그를 빼고 인용 형식과 정렬을 맞춘다.

## 최종 검토 기록

1. `check_01.json`의 automatic, errors, review, counts, locations, pages, plan과 해시를 읽는다. 수치 존재와 문맥 오류를 구별하고 이미지 문자·캡션 연결을 대조한다. body_index는 제목·초록 포함 0 기반 위치다.
2. `report/check_01.pages/`의 **모든 페이지**를 실제 폭 및 확대 상태로 확인한다. 쪽별로 제목 고립, 공백과 이유, 표 시작·끝과 머리글 반복, 행·ID·부호·소수점 분절, 잘림, 캡션 위치, 구조의 원자·결합·ID, 축·단위·범례·흑백 판독성을 기록한다. 하나라도 읽기 힘들거나 분절되면 FAIL. 마지막 면 여백 등 타당한 예외만 사유를 기록한다.
3. content_checklist 전 항목을 실제 위치와 대조한다. 모델별 학습·선정·범위, 자원 선택 근거, 비교 방향·극값·약물 해석, 인용 연결은 직접 확인한다. 수식·인용 등 자동 해석 불가 시 수동 확인 전 승인 금지. 추출 텍스트만으로 승인하지 않는다.
4. 초록 글자 수(공백 포함), 청사진의 자산별 역할과 본문·캡션·고찰 중복, 하단 여백, 내부 ID·감사 문구 유입을 점검한다. 초과 사유·통합 내용·필수 정보 보존을 기록하고 수정 시 재렌더링 후 전 페이지를 다시 본다.
5. 별도 `report/quality_review_record.md`에 실행 환경·명령·파일 해시·입력 PARTIAL 사유, 실제 쪽/표/그림 수, 쪽별 관찰과 주장 매핑, 문제·수정 전후·재검사 결과를 남긴다. 과학적 정확성, 내용 완결성, 학술 문체, 글꼴, 표·그림 판독성, 분량·공백, 근거 재현성을 각각 판정한다. 20쪽 초과·11pt 위반·과학 및 가독성 오류는 FAIL. 미검증은 PARTIAL로 명시하고 전체 PASS를 부여하지 않는다. 연구 한계나 원본 배포 제외는 문서 결함과 분리한다.
6. 승인한 DOCX·PDF를 `report/final_report.docx`, `report/final_report_preview.pdf`로 저장한다. 수치와 해석을 별도 판정한다. 승인본 SHA-256으로 품질 기록을 마감하고 세 파일 해시를 `report/final_sha256.txt`에 기록한다. 초안 해시 재사용 금지.
