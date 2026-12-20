# E-3.3 저장 결과 기반 보고서 생성

저장소 루트의 `.gitattributes`는 해시를 검사하는 텍스트 자료의 자동 줄바꿈 변환을 방지한다. 제출본에도 함께 포함한다.

다음 실행은 `solar_rebuild_instructions.md`를 새 Solar Pro4 세션에 전달한다. `skill/SKILL.md`가 진입점이고 `skill/references/e3_3_render_and_quality.md`에 환경·JSON 입력·명령·판정 절차가 있다. 모든 파일 경로는 저장소 기준이다. 임시 제출본은 가중치나 원본 저장소의 위치를 요구하지 않는다.

- `verified_corrections.md`와 `source_checks.json`은 원본 확인 결과다. `report_blueprint.md`와 `content_checklist.md`의 절 ID로 주장과 위치를 연결한다. 과거 지침·감사 기록은 집필 입력에서 제외한다.
- `figure_table_manifest.json`은 배치·규격·표 값, `asset_provenance.json`과 `table_sources.json`은 출처와 SHA-256이다. `build_assets.py`는 과거 추출 이력이며 실행하지 않는다. PNG와 검산 자료는 바이트를 보존한다.
- 루트에서 `python -X utf8 skill/scripts/verify_report_inputs.py`를 실행한다. `python -X utf8 experiment/e3_3/test_layout.py`는 Windows Word로 시험 전용 문서를 만든다. 실험과 원고 작성은 수행하지 않는다.
- 제출 준비 담당자는 전체 Git 작업 폴더에서 `python -X utf8 experiment/e3_3/check_submission.py`로 모의 검증한다. `submission_paths.json`에 과거 선정·필수·provenance 그림과 새 자산을 합산한다. 누락·변조 시험은 삭제되는 임시 복사본에서만 수행한다. 실제 Git 추적·재배포 허가를 보장하지 않는다.
- 로컬 전용 기록은 archive/, archive_hashes.json, review_xml.json, overview.png, assets_preview.png, layout_tests/, input_verification.json, submission_dry_run.json, validation.json이다. 구버전 검증 결과는 이력으로만 읽는다. 초기 활동 원본·생성 전체 기록·입력 SDF·외부 가중치와 과거 보고서는 경량 제출 대상에서 제외한다. `experiment/e1/references_and_licenses.md`의 권리 검토가 필요하다. ADMET 원본 경로 정정과 원자료 재검산 범위의 제약을 유지한다.
- 최종 DOCX는 별도 제출물이다. 재생성 입력에는 계획·원고·검토 기록·기존 보고서가 없다. 실제 쪽수와 판독성은 새 세션에서 확인한다.
