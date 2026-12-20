# PARP1 보고서 생성 요청

URL로 요청받으면 저장소 전체를 확보하고 `opencode.json`, `skill/`, `experiment/`가 있는 루트를 확인한다. 기존 제출 보고서는 열거나 집필에 사용하지 않는다. README 3–5절에 따라 실행 환경을 확인하고 빈 `report/`가 있는 별도 작업본의 루트에서 시작한다.

[`skill/SKILL.md`](skill/SKILL.md)와 [Solar 실행 지침](experiment/e3_3/solar_rebuild_instructions.md)을 직접 읽고 따른다. 명령과 인수는 [조판·검증 절차](skill/references/e3_3_render_and_quality.md)를 따른다.

1. `skill/scripts/verify_report_inputs.py`로 입력을 검사한다. FAIL이면 중단한다.
2. `report/plan.json`을 작성해 `skill/scripts/render_docx.py`로 사전 검사한다. 통과한 계획에 따라 `report/manuscript.json`을 새로 작성한다.
3. 같은 렌더러로 DOCX와 Word PDF를 생성하고 `skill/scripts/verify_report_output.py`로 검사한다. 자체 DOCX 생성 스크립트로 대체하지 않는다.
4. 실제 DOCX에 지정 그림 6개, 표 7개, 후보 11종의 구조와 ID가 모두 있는지 확인하고 Skill의 수동 검토까지 마친다.

필수 환경·자료가 부족하거나 검토까지 마치지 못하면 중단 지점과 제한 사항을 보고한다. 임의로 축약본을 만들거나 미승인 결과를 완료로 표시하지 않는다.
