# 보고서 근거 맵

루트 상대경로. Skill의 근거 순위에 따라 E-1 CSV의 source_path·denominator_definition을 대조한다. 원본 부재 시 verified_corrections와 경량 검산 범위만 사용한다.

| 주장 | 원본 파일·필드 | 단위/분모 및 주의 |
|---|---|---|
| ChEMBL 37 원본·C-1 funnel·동점·18,486 scaffold | `experiment/c1/validation.json` → `full.counts`, `full.top_score_ties`, `full.shortlist_scaffold_groups`; 원본 ZIP 검증 `experiment/b1_1/library_source_verification.json` | 원본 행 2,897,819과 적격 **고유 parent** 2,404,139를 구분. PARPi score는 분류 점수 |
| 타겟·구조 | `experiment/a2_1/validation.json` → CHEMBL3105/P09874; `data/reference/7kk4/source_manifest.json`(원본 7KK4.cif는 로컬); `experiment/docking/a3/docking_manifest.json` → receptor/grid/settings | 1.96 Å, Chain A/09L, autobox +4 Å. 최종 grid 수치는 CLI 미출력 |
| redock | `experiment/docking/a3/validation.json` → `top1_range_A`, `rmsd_method`, `runs`; `experiment/docking/a3/docking_manifest.json` | 3 seeds의 top1 RMSD 1.0135–1.0263 Å. 단일 리간드/구조의 pose 회복 |
| PARPi 평가 | `experiment/b1_1/validation.json` → `parpi_adjusted`; `experiment/b1/validation.json` → `official_test` | 공식 378행 중 공식 학습군과 구조 중복 3행 제거. 조정 375행 ROC-AUC/AP와 양성비율 0.824 |
| PARP1 IC50 정제·scaffold split | `scripts/curate_parp1_b1.py`; `experiment/b1/curation_metrics.json`; `experiment/activity/b1/parp1_curated.csv` | 2,872→605→571→570 parent, 250 scaffold, 476/47/47, seed 42, pIC50 중앙값 |
| Lipinski 필터 | `configs/c1_screening.json` → `preprocess.lipinski`; `experiment/c1/validation.json` | MW≤500, LogP≤5, HBD≤5, HBA≤10, 위반 최대 1; 정규화 성공 행과 적격 고유 parent 분모 구분 |
| RF/Chemprop/ESOL | `experiment/b1_1/validation.json` → `baseline.morgan_rf`, `baseline.train_mean`, `chemprop`, `esol_mlp.metrics`; `experiment/b1_1/model_manifest.json` | RF/Chemprop n=47 pIC50 RMSE; ESOL n=67 log mol/L RMSE. 서로 다른 과제·데이터셋 |
| ADMET 출력 | `experiment/a2/model_manifest.json` → `models.admet_ai.output_semantics`; `experiment/c2/admet_endpoint_metadata.csv`; `experiment/c2_1/phase_c2_1_report.md` | 52개 속성/모델 출력+52 백분위=104열. AMES/hERG/DILI 원시 0–1 예측은 실측 독성 아님. E-1 경로보다 a2 우선. 장치는 experiment/a2_1/validation.json의 checks.admet_environment(cpu) |
| B/C 전략과 실제 대상 | `experiment/c2_1/selection_comparison.json`; `experiment/c3/selection_manifest.json` → `counts`, `selection`, `risk_flags` | A/B/C 비교 전략과 실제 B1000+C1000 선별을 구분. 비무작위 |
| A/B/C 점수식과 백분위 | `scripts/analyze_c2_1.py` → `priority_a`, `priority_b`, `percentile_reference`; `experiment/c2_1/selection_comparison.json` → `method` | 3만 개 기준 평균 순위. B 위험 감소 항은 세 1−P의 평균 |
| C-3 성공/실패·다양성 | `experiment/c3_1/validation.json`; `experiment/c3_1/phase_c3_1_summary.md`; `experiment/c3_1/original_stereo_lineage_summary.json` | B647/1000, C512/1000, 실패 841=준비 838+출력 검증 3. 성공 1018 scaffold/실패 전용 701 |
| D-1 6개·민감도·참조 약물 | `experiment/d1/final_candidates.csv`, `experiment/d1/validation.json`, `experiment/d1/rank_sensitivity.csv`, `experiment/d1/selection_rationale.md`, `experiment/d1/reference_docking_validation.json` top1 ↔ reference_comparison.csv ↔ docking/a3/redock_summary.csv(seed 42) | 기본/활성/독성 순위 구분. Olaparib은 A-3 재사용 |
| D-2 funnel·seed·중복 | `experiment/generation/d2/full/summary.json`, `normalized.csv`, `novelty.json`, `selection.csv`, `docking.csv`, `final_candidates.csv`; 검산 `experiment/e1/corrections.md`, `validation.json` | full 미포함 시 E-1 key_results·candidate_summary. 원본 일치 11 중 적격 10, 적격 비중복 997 |
| D-2 최종 5개 변화 | `experiment/d2_1/candidate_comparison.csv` → `*_seed`, `*_candidate`, `*_delta`; `experiment/e1/candidate_summary.csv` | 보고용 Δ는 후보−출발로 직접 계산. CSV 역부호 열은 사용하지 않는다 |
| 11종 구조·SMILES | `experiment/d1/final_candidates.csv`; `experiment/d2_1/candidate_comparison.csv`; `experiment/e1/candidate_summary.csv`; 필수 그림 `experiment/e3_3/D1.png`, `experiment/e3_3/D2.png` | ID·2D 구조는 A4 실폭 판독, SMILES는 CSV |
| D-2 생성 비율·도킹 실패 | `experiment/e1/key_results.csv`; 로컬 full run이 있으면 `experiment/generation/d2/full/summary.json` 및 실행 로그 | 유효율 분모 시도 1,000, 고유율 분모 유효 수. 42건 GNINA 전 3D 준비 제외 |
| 실행 자원 | `experiment/benchmark/c1_parallel/results.json` settings, `configs/c1_screening.json`, `experiment/c1/validation.json`, `experiment/environment/d2/model_manifest.json` cuda_host | RTX 4060 8 GB 한 장. RDKit 5,000/wall_seconds(1/4/8/16 worker) 399/1824/2386/2159행/초, PARPi 1,000개 throughput_s(1×128→2×128) 64.8→113.5개/초. 채택 CPU 8 worker·GPU 2×128. ADMET·Mol2Mol CPU, 도킹 대상 2,000·150 |
| GNINA B-2 8리간드 | `experiment/benchmark/b2/dock_A/summary.json`, `dock_B/summary.json` → `workers`, `threads_per_worker`, `wall_s`, `success` | 단일 GPU 공유 1 worker 45.313초 vs 2 workers 29.579초; 8/8 성공 |

E-1 key_results는 분모·출처, model_inventory는 버전·가중치(a2·b1_1·environment/d2의 model_manifest와 대조), candidate_summary는 11종 구조·점수·변화, references_and_licenses는 서지·배포 제약 참조.
